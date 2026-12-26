#ifndef CATALYST_EVO_INTERNAL_PRODUCT_BUNDLE_H
#define CATALYST_EVO_INTERNAL_PRODUCT_BUNDLE_H

#include "internal/product_cli.h"
#include "internal/project_json.h"

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define EVO_PRODUCT_SHA256_TEXT_SIZE 65U
#define EVO_PRODUCT_CHECKSUMS_NAME "SHA256SUMS"
#define EVO_PRODUCT_BUNDLE_FILES 131072U
#define EVO_PRODUCT_BUNDLE_SCHEMA "catalyst.evo.evidence-bundle.v1"
#define EVO_PRODUCT_REPLAY_SCHEMA "catalyst.evo.replay-evidence.v1"

typedef struct evo_product_sha256 {
    uint32_t state[8];
    uint64_t bytes;
    unsigned char block[64];
    size_t used;
} evo_product_sha256_t;

void evo_product_sha256_begin(evo_product_sha256_t *context);
void evo_product_sha256_update(evo_product_sha256_t *context, const void *bytes, size_t size);
void evo_product_sha256_finish(evo_product_sha256_t *context, char text[EVO_PRODUCT_SHA256_TEXT_SIZE]);
bool evo_product_sha256_file(int descriptor, char text[EVO_PRODUCT_SHA256_TEXT_SIZE]);

/* Write SHA256SUMS over every regular file below the directory. */
bool evo_product_bundle_seal(int directory_fd);

/* Require SHA256SUMS to cover exactly the files present, all unmodified.
 * The seal text receives the digest of SHA256SUMS itself. */
bool evo_product_bundle_verify(int directory_fd, char seal[EVO_PRODUCT_SHA256_TEXT_SIZE]);

typedef struct evo_product_document {
    char *text;
    size_t bytes;
    evo_project_json_token_t *tokens;
    size_t count;
} evo_product_document_t;

bool evo_product_document_parse(evo_product_document_t *document, size_t token_capacity);
bool evo_product_document_read(int root, const char *name, evo_product_document_t *document);
void evo_product_document_destroy(evo_product_document_t *document);
bool evo_product_member(const evo_product_document_t *document, size_t object,
                        const char *name, size_t *index);
bool evo_product_string(const evo_product_document_t *document, size_t object,
                        const char *name, char *output, size_t capacity);
bool evo_product_string_is(const evo_product_document_t *document, size_t object,
                           const char *name, const char *expected);
bool evo_product_number(const evo_product_document_t *document, size_t object,
                        const char *name, uint64_t *value);
bool evo_product_boolean(const evo_product_document_t *document, size_t object,
                         const char *name, bool *value);
bool evo_product_fingerprint(const char *value);

/* Read and cross-check the baseline and analysis evidence below root. */
int evo_product_native_evidence(int root, evo_product_summary_t *summary);

#endif
