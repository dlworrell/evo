#if defined(__APPLE__)
#define _DARWIN_C_SOURCE
#endif
#define _POSIX_C_SOURCE 200809L

#include "internal/product_bundle.h"
#include "internal/project_candidate_internal.h"
#include "internal/project_runtime.h"

#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

/* FIPS 180-4 SHA-256. The digest binds a retained bundle's bytes; the FNV
 * labels inside native evidence remain diagnostic identities only. */
static const uint32_t evo_product_sha256_constants[64] = {
    0x428a2f98U, 0x71374491U, 0xb5c0fbcfU, 0xe9b5dba5U, 0x3956c25bU, 0x59f111f1U, 0x923f82a4U, 0xab1c5ed5U,
    0xd807aa98U, 0x12835b01U, 0x243185beU, 0x550c7dc3U, 0x72be5d74U, 0x80deb1feU, 0x9bdc06a7U, 0xc19bf174U,
    0xe49b69c1U, 0xefbe4786U, 0x0fc19dc6U, 0x240ca1ccU, 0x2de92c6fU, 0x4a7484aaU, 0x5cb0a9dcU, 0x76f988daU,
    0x983e5152U, 0xa831c66dU, 0xb00327c8U, 0xbf597fc7U, 0xc6e00bf3U, 0xd5a79147U, 0x06ca6351U, 0x14292967U,
    0x27b70a85U, 0x2e1b2138U, 0x4d2c6dfcU, 0x53380d13U, 0x650a7354U, 0x766a0abbU, 0x81c2c92eU, 0x92722c85U,
    0xa2bfe8a1U, 0xa81a664bU, 0xc24b8b70U, 0xc76c51a3U, 0xd192e819U, 0xd6990624U, 0xf40e3585U, 0x106aa070U,
    0x19a4c116U, 0x1e376c08U, 0x2748774cU, 0x34b0bcb5U, 0x391c0cb3U, 0x4ed8aa4aU, 0x5b9cca4fU, 0x682e6ff3U,
    0x748f82eeU, 0x78a5636fU, 0x84c87814U, 0x8cc70208U, 0x90befffaU, 0xa4506cebU, 0xbef9a3f7U, 0xc67178f2U};

static uint32_t evo_product_rotate(uint32_t value, unsigned int count)
{
    return (value >> count) | (value << (32U - count));
}

static void evo_product_sha256_block(evo_product_sha256_t *context)
{
    uint32_t words[64];
    uint32_t value[8];
    size_t index;

    for (index = 0U; index < 16U; index += 1U) {
        const unsigned char *bytes = &context->block[index * 4U];

        words[index] = ((uint32_t)bytes[0] << 24U) | ((uint32_t)bytes[1] << 16U) |
                       ((uint32_t)bytes[2] << 8U) | (uint32_t)bytes[3];
    }
    for (index = 16U; index < 64U; index += 1U) {
        const uint32_t left = words[index - 15U];
        const uint32_t right = words[index - 2U];
        const uint32_t s0 = evo_product_rotate(left, 7U) ^ evo_product_rotate(left, 18U) ^ (left >> 3U);
        const uint32_t s1 = evo_product_rotate(right, 17U) ^ evo_product_rotate(right, 19U) ^ (right >> 10U);

        words[index] = words[index - 16U] + s0 + words[index - 7U] + s1;
    }
    for (index = 0U; index < 8U; index += 1U) {
        value[index] = context->state[index];
    }
    for (index = 0U; index < 64U; index += 1U) {
        const uint32_t s1 = evo_product_rotate(value[4], 6U) ^ evo_product_rotate(value[4], 11U) ^
                            evo_product_rotate(value[4], 25U);
        const uint32_t choice = (value[4] & value[5]) ^ (~value[4] & value[6]);
        const uint32_t first = value[7] + s1 + choice + evo_product_sha256_constants[index] + words[index];
        const uint32_t s0 = evo_product_rotate(value[0], 2U) ^ evo_product_rotate(value[0], 13U) ^
                            evo_product_rotate(value[0], 22U);
        const uint32_t majority = (value[0] & value[1]) ^ (value[0] & value[2]) ^ (value[1] & value[2]);

        value[7] = value[6];
        value[6] = value[5];
        value[5] = value[4];
        value[4] = value[3] + first;
        value[3] = value[2];
        value[2] = value[1];
        value[1] = value[0];
        value[0] = first + s0 + majority;
    }
    for (index = 0U; index < 8U; index += 1U) {
        context->state[index] += value[index];
    }
    context->used = 0U;
}

void evo_product_sha256_begin(evo_product_sha256_t *context)
{
    *context = (evo_product_sha256_t){
        .state = {0x6a09e667U, 0xbb67ae85U, 0x3c6ef372U, 0xa54ff53aU,
                  0x510e527fU, 0x9b05688cU, 0x1f83d9abU, 0x5be0cd19U}};
}

void evo_product_sha256_update(evo_product_sha256_t *context, const void *bytes, size_t size)
{
    const unsigned char *input = bytes;

    for (size_t index = 0U; index < size; index += 1U) {
        context->block[context->used] = input[index];
        context->used += 1U;
        if (context->used == sizeof(context->block)) {
            evo_product_sha256_block(context);
        }
    }
    context->bytes += (uint64_t)size;
}

void evo_product_sha256_finish(evo_product_sha256_t *context, char text[EVO_PRODUCT_SHA256_TEXT_SIZE])
{
    static const char digits[] = "0123456789abcdef";
    const uint64_t bits = context->bytes * 8U;
    const unsigned char marker = 0x80U;
    const unsigned char zero = 0U;
    unsigned char length[8];
    size_t index;

    for (index = 0U; index < sizeof(length); index += 1U) {
        length[index] = (unsigned char)((bits >> (56U - (8U * index))) & 0xffU);
    }
    evo_product_sha256_update(context, &marker, 1U);
    while (context->used != 56U) {
        evo_product_sha256_update(context, &zero, 1U);
    }
    evo_product_sha256_update(context, length, sizeof(length));
    for (index = 0U; index < 64U; index += 1U) {
        text[index] = digits[(context->state[index / 8U] >> (28U - (4U * (index % 8U)))) & 0xfU];
    }
    text[64] = '\0';
}

bool evo_product_sha256_file(int descriptor, char text[EVO_PRODUCT_SHA256_TEXT_SIZE])
{
    unsigned char buffer[16384];
    evo_product_sha256_t context;

    evo_product_sha256_begin(&context);
    for (;;) {
        const ssize_t count = read(descriptor, buffer, sizeof(buffer));

        if (count < 0 && errno == EINTR) {
            continue;
        }
        if (count < 0) {
            return false;
        }
        if (count == 0) {
            break;
        }
        evo_product_sha256_update(&context, buffer, (size_t)count);
    }
    evo_product_sha256_finish(&context, text);
    return true;
}

typedef struct evo_product_paths {
    char **items;
    size_t count;
    size_t capacity;
} evo_product_paths_t;

static void evo_product_paths_destroy(evo_product_paths_t *paths)
{
    for (size_t index = 0U; index < paths->count; index += 1U) {
        evo_project_release(paths->items[index]);
    }
    evo_project_release(paths->items);
    *paths = (evo_product_paths_t){0};
}

static bool evo_product_paths_add(evo_product_paths_t *paths, const char *path)
{
    if (paths->count >= EVO_PRODUCT_BUNDLE_FILES) {
        errno = EFBIG;
        return false;
    }
    if (paths->count == paths->capacity) {
        const size_t capacity = paths->capacity == 0U ? 256U : paths->capacity * 2U;
        char **items = evo_project_allocate_zeroed(capacity, sizeof(*items));

        if (items == NULL) {
            errno = ENOMEM;
            return false;
        }
        for (size_t index = 0U; index < paths->count; index += 1U) {
            items[index] = paths->items[index];
        }
        evo_project_release(paths->items);
        paths->items = items;
        paths->capacity = capacity;
    }
    paths->items[paths->count] = evo_candidate_duplicate(path);
    if (paths->items[paths->count] == NULL) {
        errno = ENOMEM;
        return false;
    }
    paths->count += 1U;
    return true;
}

static bool evo_product_paths_collect(int directory_fd, const char *prefix, size_t depth, evo_product_paths_t *paths)
{
    const int copy = depth > 128U ? -1 : openat(directory_fd, ".", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    DIR *directory = copy < 0 ? NULL : fdopendir(copy);
    struct dirent *entry;
    bool success = true;

    if (directory == NULL) {
        if (copy >= 0) {
            (void)close(copy);
        }
        return false;
    }
    errno = 0;
    while (success && (entry = readdir(directory)) != NULL) {
        char path[EVO_PRODUCT_PATH_BYTES];
        struct stat metadata;

        if (strcmp(entry->d_name, ".") == 0 || strcmp(entry->d_name, "..") == 0) {
            continue;
        }
        const int written = evo_project_format(path, sizeof(path), "%s%s%s", prefix,
                                               prefix[0] == '\0' ? "" : "/", entry->d_name);
        /* The checksum text is line based, so no name may contain a newline or
         * the backslash that sha256sum reserves for escaping. */
        success = written > 0 && (size_t)written < sizeof(path) &&
                  strpbrk(entry->d_name, "\n\r\\") == NULL &&
                  fstatat(directory_fd, entry->d_name, &metadata, AT_SYMLINK_NOFOLLOW) == 0;
        if (success && S_ISDIR(metadata.st_mode)) {
            const int child = openat(directory_fd, entry->d_name, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);

            success = child >= 0 && evo_product_paths_collect(child, path, depth + 1U, paths);
            if (child >= 0) {
                (void)close(child);
            }
        } else if (success) {
            success = S_ISREG(metadata.st_mode) &&
                      (strcmp(path, EVO_PRODUCT_CHECKSUMS_NAME) == 0 || evo_product_paths_add(paths, path));
        }
        errno = 0;
    }
    return closedir(directory) == 0 && success;
}

static int evo_product_paths_compare(const void *left, const void *right)
{
    const char *const *first = left;
    const char *const *second = right;

    return strcmp(*first, *second);
}

/* Canonical checksum text for the files that are present now. */
static bool evo_product_checksums(int directory_fd, evo_candidate_buffer_t *text)
{
    evo_product_paths_t paths = {0};
    size_t capacity = 1U;
    bool success = evo_product_paths_collect(directory_fd, "", 0U, &paths) && paths.count > 0U;

    if (success) {
        qsort(paths.items, paths.count, sizeof(*paths.items), evo_product_paths_compare);
        for (size_t index = 0U; index < paths.count; index += 1U) {
            capacity += strlen(paths.items[index]) + 67U;
        }
        success = evo_candidate_buffer_open(text, capacity);
    }
    for (size_t index = 0U; success && index < paths.count; index += 1U) {
        char digest[EVO_PRODUCT_SHA256_TEXT_SIZE];
        const int descriptor = evo_product_open_relative(directory_fd, paths.items[index], false);

        success = descriptor >= 0 && evo_product_sha256_file(descriptor, digest) &&
                  evo_candidate_buffer_append_text(text, digest) &&
                  evo_candidate_buffer_append_text(text, "  ") &&
                  evo_candidate_buffer_append_text(text, paths.items[index]) &&
                  evo_candidate_buffer_append_text(text, "\n");
        if (descriptor >= 0) {
            (void)close(descriptor);
        }
    }
    evo_product_paths_destroy(&paths);
    return success;
}

bool evo_product_bundle_seal(int directory_fd)
{
    evo_candidate_buffer_t text = {0};
    const bool success = evo_product_checksums(directory_fd, &text) &&
                         evo_product_write(directory_fd, EVO_PRODUCT_CHECKSUMS_NAME, text.bytes, text.size);

    evo_candidate_buffer_close(&text);
    return success;
}

bool evo_product_bundle_verify(int directory_fd, char seal[EVO_PRODUCT_SHA256_TEXT_SIZE])
{
    evo_candidate_buffer_t expected = {0};
    evo_product_sha256_t context;
    char *recorded = NULL;
    size_t size = 0U;
    const int descriptor = evo_product_open_relative(directory_fd, EVO_PRODUCT_CHECKSUMS_NAME, false);
    bool success = descriptor >= 0 && evo_product_read(descriptor, EVO_PRODUCT_EVIDENCE_BYTES, &recorded, &size);

    if (descriptor >= 0) {
        (void)close(descriptor);
    }
    success = success && evo_product_checksums(directory_fd, &expected) &&
              expected.size == size && memcmp(expected.bytes, recorded, size) == 0;
    if (success) {
        evo_product_sha256_begin(&context);
        evo_product_sha256_update(&context, recorded, size);
        evo_product_sha256_finish(&context, seal);
    }
    evo_candidate_buffer_close(&expected);
    evo_project_release(recorded);
    return success;
}
