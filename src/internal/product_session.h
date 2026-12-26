#ifndef CATALYST_EVO_INTERNAL_PRODUCT_SESSION_H
#define CATALYST_EVO_INTERNAL_PRODUCT_SESSION_H

#include "internal/product_cli.h"
#include "internal/project_analysis.h"
#include "internal/project_manifest.h"
#include "internal/project_provider_adapters.h"
#include "internal/project_provider_clang.h"

/*
 * Shared, stage-owned preparation for analyze, evolve and replay. Opening a
 * session parses the manifest, plans the providers, captures the baseline and
 * analyzes it below the operation's private stage. Every later step reads the
 * captured snapshot, never the caller's project.
 */
typedef struct evo_product_session {
    evo_product_stage_t *stage;
    const volatile sig_atomic_t *interrupted;
    char input_path[EVO_PRODUCT_PATH_BYTES];
    char compiler_version[8192];
    char *manifest_text;
    size_t manifest_size;
    char **environment;
    evo_project_manifest_t manifest;
    evo_project_baseline_t baseline;
    evo_project_analysis_t analysis;
    evo_project_clang_analysis_context_t clang;
    evo_project_sandbox_command_context_t runner;
} evo_product_session_t;

typedef struct evo_product_session_request {
    evo_project_command_operation_t operation;
    const char *manifest;
    const char *input;
    /* Canonical evidence directory, or NULL for analyze. */
    const char *evidence_path;
    const char *checkpoint;
    bool resume;
} evo_product_session_request_t;

int evo_product_session_open(const evo_product_session_request_t *request,
                             evo_product_stage_t *stage,
                             const volatile sig_atomic_t *interrupted,
                             evo_product_session_t *session);
void evo_product_session_close(evo_product_session_t *session);

/* Run one command in a workspace under the manifest budget. The result must be
 * destroyed by the caller. */
evo_project_sandbox_status_t evo_product_session_run(
    const evo_product_session_t *session, const char *workspace,
    size_t argument_count, const char *const *arguments,
    evo_project_sandbox_result_t *result);

#endif
