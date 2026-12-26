#ifndef CATALYST_EVO_INTERNAL_PRODUCT_EVALUATION_H
#define CATALYST_EVO_INTERNAL_PRODUCT_EVALUATION_H

#include "internal/product_bundle.h"
#include "internal/product_session.h"
#include "internal/project_assurance.h"
#include "internal/project_candidate_internal.h"
#include "internal/project_measurement.h"
#include "internal/project_search.h"

#define EVO_PRODUCT_JOURNAL_SCHEMA "catalyst.evo.evaluation-journal.v1"
#define EVO_PRODUCT_SEARCH_POLICY_ID "catalyst.evo.product-search-policy.v1"
#define EVO_PRODUCT_ORCHESTRATION_POLICY_ID "catalyst.evo.product-orchestration-policy.v1"
#define EVO_PRODUCT_ASSURANCE_POLICY_ID "catalyst.evo.product-assurance-policy.v1"
#define EVO_PRODUCT_SCREENING_POLICY_ID "catalyst.evo.product-screening-measurement.v1"
#define EVO_PRODUCT_CONFIRMATION_POLICY_ID "catalyst.evo.product-confirmation-measurement.v1"

/* One finalist is accepted only by a fresh confirmation run. With at most
 * three finalists, a one-sided sign-test bound of 1/60 per finalist keeps the
 * family-wise error of the whole evolve run at or below 1/20. */
#define EVO_PRODUCT_MAX_FINALISTS 3U
#define EVO_PRODUCT_CONFIRMATION_PAIRS 10U
#define EVO_PRODUCT_CONFIRMATION_RISK 60U

typedef struct evo_product_evaluation {
    char recipe[EVO_PROJECT_FINGERPRINT_TEXT_SIZE];
    char candidate[EVO_PROJECT_FINGERPRINT_TEXT_SIZE];
    char assurance[EVO_PROJECT_FINGERPRINT_TEXT_SIZE];
    char measurement[EVO_PROJECT_FINGERPRINT_TEXT_SIZE];
    char reason[96];
    bool measured;
    evo_fitness_t fitness;
    /* In-memory only: rebuilt by the deterministic search, never serialized. */
    unsigned char *genome;
    size_t genome_size;
} evo_product_evaluation_t;

typedef struct evo_product_sign_test {
    uint64_t pairs;
    uint64_t wins;
    /* P(at least this many wins | no effect) = tail / 2^pairs. */
    uint64_t tail;
} evo_product_sign_test_t;

typedef struct evo_product_trial {
    size_t application_count;
    evo_project_transformation_application_t *applications;
    evo_project_candidate_t candidate;
    evo_project_assurance_t assurance;
    evo_project_measurement_t measurement;
    char candidate_binary[72];
    evo_product_sign_test_t sign_test;
    /* Empty when the trial met its stage's requirements. */
    char reason[96];
} evo_product_trial_t;

typedef struct evo_product_engine {
    evo_product_session_t *session;
    evo_project_transformation_registry_t registry;
    evo_project_recipe_context_t recipe_context;
    evo_product_evaluation_t *journal;
    size_t journal_count;
    size_t journal_capacity;
    /* Replay reads recorded outcomes and never evaluates a new recipe. */
    bool journal_only;
    size_t fresh_evaluations;
    /* A sticky process exit status that ends the search. */
    int failure;
    evo_product_stage_t *checkpoint;
    char baseline_workspace[EVO_PRODUCT_PATH_BYTES];
    char baseline_binary[72];
    char binary_path[EVO_PRODUCT_PATH_BYTES];
    const char *workload;
    char *toolchain;
    char hardware[512];
    char operating_system[512];
    char *workload_identity;
} evo_product_engine_t;

int evo_product_engine_open(evo_product_session_t *session, evo_product_engine_t *engine);
void evo_product_engine_close(evo_product_engine_t *engine);

/* Serialize or load the journal. Loading replaces an empty journal only. */
bool evo_product_journal_format(const evo_product_engine_t *engine, evo_candidate_buffer_t *json);
bool evo_product_journal_load(evo_product_engine_t *engine, const char *json, size_t size);

int evo_product_checkpoint_save(evo_product_engine_t *engine);
int evo_product_checkpoint_load(const evo_product_engine_t *engine, const evo_product_stage_t *checkpoint,
                                char **journal, size_t *journal_size);

int evo_product_search(evo_product_engine_t *engine, evo_project_search_t *search);

/* Apply, materialize, build, check and measure one recipe. A nonzero return is
 * a process failure; a rejected candidate returns zero with a reason. */
int evo_product_trial_run(evo_product_engine_t *engine, const evo_project_recipe_t *recipe,
                          bool finalist, const char *directory, evo_product_trial_t *trial);
void evo_product_trial_destroy(evo_product_trial_t *trial);

void evo_product_sign_test(const evo_project_measurement_t *measurement, evo_product_sign_test_t *result);
bool evo_product_sign_test_passes(const evo_product_sign_test_t *test, uint64_t risk);

#endif
