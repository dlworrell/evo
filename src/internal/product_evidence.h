#ifndef CATALYST_EVO_INTERNAL_PRODUCT_EVIDENCE_H
#define CATALYST_EVO_INTERNAL_PRODUCT_EVIDENCE_H

#include "internal/product_evaluation.h"

#define EVO_PRODUCT_EVIDENCE_NAME "evidence.json"
#define EVO_PRODUCT_CHAMPION_NAME "champion"

typedef struct evo_product_disqualified {
    char recipe[EVO_PROJECT_FINGERPRINT_TEXT_SIZE];
    char candidate[EVO_PROJECT_FINGERPRINT_TEXT_SIZE];
    char reason[96];
    char path[64];
} evo_product_disqualified_t;

/* Everything the evidence envelope states. All pointers are borrowed. */
typedef struct evo_product_evidence_facts {
    const evo_product_engine_t *engine;
    const evo_project_search_t *search;
    const evo_project_recipe_t *recipe;
    const evo_product_trial_t *trial;
    size_t disqualified_count;
    const evo_product_disqualified_t *disqualified;
    uint64_t sign_test_risk;
    /* Replay only: digest of the replayed bundle's SHA256SUMS. */
    const char *replayed_seal;
    bool replayed_same_host;
} evo_product_evidence_facts_t;

/* Format the envelope, write evidence.json and derive both projections. */
int evo_product_evidence_publish(const evo_product_evidence_facts_t *facts, int directory_fd,
                                 evo_product_summary_t *summary);

/* Read an envelope below root and check its shape and native identities. */
int evo_product_evidence_read(int root, const evo_product_summary_t *native, evo_product_document_t *document);

/* Verify a sealed bundle or replay and derive the same projections again. */
int evo_product_evidence_report(int root, evo_product_summary_t *summary);

#endif
