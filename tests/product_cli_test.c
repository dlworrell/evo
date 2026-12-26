#define _GNU_SOURCE

#include "internal/product_cli.h"
#include "internal/product_evaluation.h"
#include "internal/project_provider_sandbox.h"
#include "internal/project_runtime.h"

#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

static int failures;

static void check(bool result, const char *message)
{
    if (!result) {
        (void)fprintf(stderr, "product CLI test: %s\n", message);
        failures += 1;
    }
}

static void check_sha256(void)
{
    /* FIPS 180-4 examples, plus the one-million-"a" vector fed in odd pieces. */
    static const struct {
        const char *text;
        const char *digest;
    } vectors[] = {
        {"", "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"},
        {"abc", "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"},
        {"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq",
         "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1"}};
    char digest[EVO_PRODUCT_SHA256_TEXT_SIZE];
    evo_product_sha256_t context;
    char piece[1000];
    size_t left = 1000000U;

    for (size_t index = 0U; index < sizeof(vectors) / sizeof(vectors[0]); index += 1U) {
        evo_product_sha256_begin(&context);
        evo_product_sha256_update(&context, vectors[index].text, strlen(vectors[index].text));
        evo_product_sha256_finish(&context, digest);
        check(strcmp(digest, vectors[index].digest) == 0, "SHA-256 published example");
    }
    for (size_t index = 0U; index < sizeof(piece); index += 1U) {
        piece[index] = 'a';
    }
    evo_product_sha256_begin(&context);
    for (size_t size = 1U; left > 0U; size = size % 997U + 1U) {
        const size_t next = size < left ? size : left;

        evo_product_sha256_update(&context, piece, next);
        left -= next;
    }
    evo_product_sha256_finish(&context, digest);
    check(strcmp(digest, "cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0") == 0,
          "SHA-256 of a long input in uneven pieces");
}

static void check_bundle_seal(int root)
{
    char first[EVO_PRODUCT_SHA256_TEXT_SIZE];
    char second[EVO_PRODUCT_SHA256_TEXT_SIZE];
    int bundle;
    int file;

    check(mkdirat(root, "bundle", 0700) == 0 && mkdirat(root, "bundle/part", 0700) == 0, "create bundle fixture");
    bundle = evo_product_open_relative(root, "bundle", true);
    check(bundle >= 0, "open bundle fixture");
    if (bundle < 0) {
        return;
    }
    file = evo_product_open_relative(bundle, "part", true);
    check(file >= 0 && evo_product_write(file, "inner", "two", 3U) && evo_product_write(bundle, "outer", "one", 3U), "write bundle files");
    check(!evo_product_bundle_verify(bundle, first), "a bundle without a seal is refused");
    check(evo_product_bundle_seal(bundle) && evo_product_bundle_verify(bundle, first), "a sealed bundle verifies");
    check(evo_product_bundle_verify(bundle, second) && strcmp(first, second) == 0, "the seal is stable");
    check(file >= 0 && evo_product_write(file, "added", "new", 3U) && !evo_product_bundle_verify(bundle, second), "an added file is refused");
    check(unlinkat(bundle, "part/added", 0) == 0 && evo_product_bundle_verify(bundle, second), "the original set verifies again");
    check(symlinkat("outer", bundle, "link") == 0 && !evo_product_bundle_verify(bundle, second), "a symbolic link is refused");
    check(unlinkat(bundle, "link", 0) == 0 && unlinkat(bundle, "outer", 0) == 0 && !evo_product_bundle_verify(bundle, second), "a missing file is refused");
    check(evo_product_write(bundle, "outer", "One", 3U) && !evo_product_bundle_verify(bundle, second), "a changed file is refused");
    if (file >= 0) {
        (void)close(file);
    }
    (void)close(bundle);
    check(evo_product_remove_tree(root, "bundle"), "remove bundle fixture");
}

static void check_sign_test(void)
{
    evo_project_measurement_sample_t samples[2U * EVO_PRODUCT_CONFIRMATION_PAIRS] = {0};
    evo_project_measurement_t measurement = {.sample_count = 2U * EVO_PRODUCT_CONFIRMATION_PAIRS, .samples = samples};
    evo_product_sign_test_t test;

    for (size_t index = 0U; index < measurement.sample_count; index += 1U) {
        samples[index].subject = index % 2U == 0U ? EVO_PROJECT_MEASUREMENT_BASELINE : EVO_PROJECT_MEASUREMENT_CANDIDATE;
        samples[index].phase = EVO_PROJECT_MEASUREMENT_RECORDED;
        samples[index].pair_index = index / 2U;
        samples[index].completed = true;
        samples[index].runtime_ns = index % 2U == 0U ? 100U : 90U;
    }
    evo_product_sign_test(&measurement, &test);
    check(test.pairs == 10U && test.wins == 10U && test.tail == 1U, "ten wins have one outcome in 1024");
    samples[1].runtime_ns = 100U;
    evo_product_sign_test(&measurement, &test);
    check(test.wins == 9U && test.tail == 11U, "a tie counts against the candidate");
    check(evo_product_sign_test_passes(&test, EVO_PRODUCT_CONFIRMATION_RISK), "nine of ten wins confirm a finalist");
    samples[3].completed = false;
    evo_product_sign_test(&measurement, &test);
    check(test.wins == 8U && test.tail == 56U, "an incomplete run counts against the candidate");
    check(!evo_product_sign_test_passes(&test, EVO_PRODUCT_CONFIRMATION_RISK) &&
              !evo_product_sign_test_passes(&test, 20U),
          "eight of ten wins confirm nothing");
    test = (evo_product_sign_test_t){0};
    check(!evo_product_sign_test_passes(&test, 20U), "no measurement confirms nothing");
}

static void check_json_token_bound(void)
{
    static const char *const documents[] = {
        "0", "[]", "{}", "[1,2,3]", "{\"a\":{\"b\":[1,{\"c\":null}]},\"d,:\":\"[{\"}"};
    evo_project_json_token_t tokens[64];

    for (size_t index = 0U; index < sizeof(documents) / sizeof(documents[0]); index += 1U) {
        const size_t size = strlen(documents[index]);
        const size_t bound = evo_project_json_token_bound(documents[index], size);
        size_t count = 0U;

        check(bound <= 64U && evo_project_json_parse(documents[index], size, tokens, bound, 16U, &count) == EVO_PROJECT_JSON_SUCCESS && count <= bound,
              "the token bound is enough for the document");
    }
}

int main(void)
{
    check_sha256();
    check_sign_test();
    check_json_token_bound();
    char temporary[] = "/tmp/evo-product-cli-XXXXXX";
    char absolute[EVO_PRODUCT_PATH_BYTES];
    char path[EVO_PRODUCT_PATH_BYTES];
    char resolved[EVO_PRODUCT_PATH_BYTES];
    char *created = mkdtemp(temporary);
    char *root = created == NULL ? NULL : realpath(created, resolved);
    if (root == NULL) {
        return 1;
    }
    const int directory = evo_product_open_path(root, true, absolute);
    check(directory >= 0 && strcmp(root, absolute) == 0, "open explicit directory");
    if (directory < 0) {
        return 1;
    }
    check_bundle_seal(directory);
    check(evo_product_write(directory, "source", "original", 8U), "create regular source fixture");
    check(symlinkat("source", directory, "alias") == 0, "create symlink fixture");
    check(evo_product_open_relative(directory, "alias", false) < 0, "reject symlink file");
    check(evo_product_open_relative(directory, "../source", false) < 0, "reject parent traversal");
    check(evo_product_path_contains(root, root), "same path intersects");
    check(!evo_product_path_contains("/tmp/root", "/tmp/root-sibling"), "prefix is not directory containment");
    int source = evo_product_open_relative(directory, "source", false);
    char *bytes = NULL;
    size_t size = 0U;
    check(source >= 0 && !evo_product_read(source, 4U, &bytes, &size) && errno == EFBIG, "oversized file rejected before allocation");
    if (source >= 0) {
        (void)close(source);
    }
    check(mkfifoat(directory, "fifo", 0600) == 0, "create FIFO fixture");
    check(evo_product_open_relative(directory, "fifo", false) < 0, "special input rejected without blocking");

    evo_product_stage_t stage = {.parent_fd = -1, .directory_fd = -1};
    check(evo_project_format(path, sizeof(path), "%s/output", root) > 0, "format output fixture");
    check(evo_product_stage_prepare(path, &stage), "prepare explicit new output");
    check(access(path, F_OK) != 0 && stage.directory_fd < 0, "preflight creates no output or stage");
    check(evo_product_stage_begin(&stage), "begin owned private stage");
    check(evo_product_write(stage.directory_fd, "payload", "ours", 4U), "write staged payload");
    check(mkdirat(directory, "output", 0700) == 0, "simulate concurrent output creation");
    const int winner = openat(directory, "output", O_RDONLY | O_DIRECTORY);
    check(winner >= 0 && evo_product_write(winner, "marker", "winner", 6U), "retain concurrent creator marker");
    if (winner >= 0) {
        (void)close(winner);
    }
    check(!evo_product_stage_publish(&stage), "atomic publication cannot replace concurrent output");
    check(evo_product_stage_destroy(&stage), "discard only owned stage");
    source = evo_product_open_relative(directory, "output/marker", false);
    check(source >= 0, "concurrent output remains untouched");
    if (source >= 0) {
        (void)close(source);
    }
    check(unlinkat(directory, "output/marker", 0) == 0 && unlinkat(directory, "output", AT_REMOVEDIR) == 0, "remove own race fixture");

    check(evo_product_stage_prepare(path, &stage) && evo_product_stage_begin(&stage), "new successful publication");
    check(evo_product_write(stage.directory_fd, "payload", "complete", 8U), "write complete payload");
#if defined(__linux__)
    check(evo_product_stage_publish(&stage), "atomic no-replace directory commit");
    check(evo_product_stage_destroy(&stage), "release published ownership without deletion");
    source = evo_product_open_relative(directory, "output/payload", false);
    check(source >= 0 && evo_product_read(source, 8U, &bytes, &size), "read committed bytes");
    check(bytes != NULL && size == 8U && memcmp(bytes, "complete", 8U) == 0, "committed bytes exact");
    evo_project_release(bytes);
    if (source >= 0) {
        (void)close(source);
    }
    check(unlinkat(directory, "output/payload", 0) == 0 && unlinkat(directory, "output", AT_REMOVEDIR) == 0, "remove own committed fixture");
#else
    check(!evo_product_stage_publish(&stage), "unsupported atomic publication fails closed");
    check(evo_product_stage_destroy(&stage), "unsupported platform discards owned stage");
#endif
    check(chmod(root, 0777) == 0, "create unsafe parent mode");
    check(!evo_product_stage_prepare(path, &stage), "reject shared writable output parent");
    check(evo_product_stage_destroy(&stage), "failed preflight releases descriptors");
    check(chmod(root, 0700) == 0, "restore fixture parent mode");

    volatile sig_atomic_t canceled = 1;
    static const char *const arguments[] = {"/bin/true"};
    const evo_project_sandbox_command_t command = {
        .schema_version = EVO_PROJECT_SANDBOX_SCHEMA_VERSION,
        .workspace_path = root,
        .working_directory = ".",
        .argument_count = 1U,
        .arguments = arguments,
        .limits = {1000U, 67108864U, 8U, 1048576U, 4096U, 1000U, false},
        .cancel_requested = &canceled,
    };
    evo_project_sandbox_result_t result = {0};
    check(evo_project_sandbox_run(&command, &result) == EVO_PROJECT_SANDBOX_ERROR_INTERRUPTED,
          "pre-cancellation refuses admission before probing or child execution");
    check(result.private_owner == NULL && !result.completed, "canceled work has no result ownership");

    check(unlinkat(directory, "fifo", 0) == 0 && unlinkat(directory, "alias", 0) == 0 && unlinkat(directory, "source", 0) == 0, "remove own inputs");
    check(close(directory) == 0 && rmdir(root) == 0, "all stage ownership settled");
    return failures == 0 ? 0 : 1;
}
