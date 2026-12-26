#define _POSIX_C_SOURCE 200809L

#include "internal/product_evidence.h"
#include "internal/project_provider.h"
#include "internal/project_runtime.h"

#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

/* State of one evolve or replay run. */
typedef struct evo_product_evolution {
    const evo_product_evolution_request_t *request;
    evo_product_stage_t *stage;
    evo_product_stage_t checkpoint;
    int evidence_fd;
    char evidence_path[EVO_PRODUCT_PATH_BYTES];
    char seal[EVO_PRODUCT_SHA256_TEXT_SIZE];
    evo_product_summary_t recorded;
    evo_product_document_t envelope;
    evo_product_session_t session;
    evo_product_engine_t engine;
    evo_project_search_t search;
    evo_product_trial_t trial;
    evo_project_recipe_t recipe;
    size_t disqualified_count;
    evo_product_disqualified_t disqualified[EVO_PRODUCT_MAX_FINALISTS];
} evo_product_evolution_t;

static int evo_product_mismatch(const char *what)
{
    (void)fprintf(stderr, "evo: replay: %s differs from the recorded bundle\n", what);
    return EVO_PROJECT_COMMAND_EXIT_REPLAY_MISMATCH;
}

static bool evo_product_disjoint(const char *left, const char *right)
{
    return !evo_product_path_contains(left, right) && !evo_product_path_contains(right, left);
}

static int evo_product_open_checkpoint(evo_product_evolution_t *run)
{
    const evo_product_evolution_request_t *request = run->request;
    const bool replay = request->operation == EVO_PROJECT_COMMAND_REPLAY;
    bool exists = false;

    if (request->checkpoint == NULL) {
        return EVO_PROJECT_COMMAND_EXIT_SUCCESS;
    }
    if (!evo_product_stage_resolve(request->checkpoint, &run->checkpoint, &exists) ||
        !evo_product_disjoint(run->checkpoint.output_path, run->stage->output_path) ||
        !evo_product_disjoint(run->checkpoint.output_path, run->evidence_path)) {
        (void)fprintf(stderr, "evo: checkpoint: a separate path with a safe, existing parent is required\n");
        return EVO_PROJECT_COMMAND_EXIT_CONFIGURATION;
    }
    if (exists != (request->resume || replay)) {
        (void)fprintf(stderr, "evo: checkpoint: %s\n",
                      exists ? "the file exists; pass --resume to continue from it" : "the file does not exist");
        return EVO_PROJECT_COMMAND_EXIT_CONFIGURATION;
    }
    return EVO_PROJECT_COMMAND_EXIT_SUCCESS;
}

static int evo_product_open_evidence(evo_product_evolution_t *run)
{
    int status;

    run->evidence_fd = evo_product_open_path(run->request->evidence, true, run->evidence_path);
    if (run->evidence_fd < 0) {
        (void)fprintf(stderr, "evo: evidence: the directory is missing or unsafe\n");
        return EVO_PROJECT_COMMAND_EXIT_CONFIGURATION;
    }
    if (!evo_product_disjoint(run->evidence_path, run->stage->output_path)) {
        (void)fprintf(stderr, "evo: configuration: evidence and output must be disjoint\n");
        return EVO_PROJECT_COMMAND_EXIT_CONFIGURATION;
    }
    status = evo_product_native_evidence(run->evidence_fd, &run->recorded);
    if (status != EVO_PROJECT_COMMAND_EXIT_SUCCESS || run->request->operation != EVO_PROJECT_COMMAND_REPLAY) {
        return status;
    }
    if (!evo_product_bundle_verify(run->evidence_fd, run->seal)) {
        (void)fprintf(stderr, "evo: evidence: a file is missing, added or changed since the bundle was sealed\n");
        return EVO_PROJECT_COMMAND_EXIT_CONFIGURATION;
    }
    status = evo_product_evidence_read(run->evidence_fd, &run->recorded, &run->envelope);
    if (status == EVO_PROJECT_COMMAND_EXIT_SUCCESS &&
        !evo_product_string_is(&run->envelope, 0U, "schema", EVO_PRODUCT_BUNDLE_SCHEMA)) {
        (void)fprintf(stderr, "evo: evidence: replay requires a bundle written by evolve\n");
        status = EVO_PROJECT_COMMAND_EXIT_CONFIGURATION;
    }
    return status;
}

/* The providers in this build must be the recorded ones, in the same order. */
static bool evo_product_providers_match(const evo_product_document_t *envelope)
{
    size_t providers;
    size_t token;

    if (!evo_product_member(envelope, 0U, "providers", &providers) ||
        envelope->tokens[providers].type != EVO_PROJECT_JSON_ARRAY ||
        envelope->tokens[providers].child_count != evo_project_provider_registry_count()) {
        return false;
    }
    token = providers + 1U;
    for (size_t index = 0U; index < evo_project_provider_registry_count(); index += 1U) {
        const evo_project_provider_record_t *provider = evo_project_provider_registry_at(index);
        uint64_t version = 0U;
        uint64_t capabilities = 0U;

        if (!evo_product_string_is(envelope, token, "identity", provider->identity) ||
            !evo_product_number(envelope, token, "implementation_version", &version) || version != provider->implementation_version ||
            !evo_product_number(envelope, token, "capabilities", &capabilities) || capabilities != provider->capabilities) {
            return false;
        }
        token = evo_project_json_next(envelope->tokens, envelope->count, token);
    }
    return true;
}

static bool evo_product_recorded_file(const evo_product_evolution_t *run, const char *path, char **bytes, size_t *size)
{
    const int descriptor = evo_product_open_relative(run->evidence_fd, path, false);
    const bool success = descriptor >= 0 && evo_product_read(descriptor, EVO_PRODUCT_EVIDENCE_BYTES, bytes, size);

    if (descriptor >= 0) {
        (void)close(descriptor);
    }
    return success;
}

static bool evo_product_same_file(const evo_product_evolution_t *run, const char *path, const char *bytes, size_t size)
{
    char *recorded = NULL;
    size_t recorded_size = 0U;
    const bool same = evo_product_recorded_file(run, path, &recorded, &recorded_size) &&
                      recorded_size == size && memcmp(recorded, bytes, size) == 0;

    evo_project_release(recorded);
    return same;
}

static int evo_product_load_journal(evo_product_evolution_t *run)
{
    const bool replay = run->request->operation == EVO_PROJECT_COMMAND_REPLAY;
    char *journal = NULL;
    char *checkpoint = NULL;
    size_t journal_size = 0U;
    size_t checkpoint_size = 0U;
    int status = EVO_PROJECT_COMMAND_EXIT_SUCCESS;

    if (run->request->checkpoint != NULL && (replay || run->request->resume)) {
        status = evo_product_checkpoint_load(&run->engine, &run->checkpoint, &checkpoint, &checkpoint_size);
    }
    if (status == EVO_PROJECT_COMMAND_EXIT_SUCCESS && replay &&
        !evo_product_recorded_file(run, "search/evaluations.json", &journal, &journal_size)) {
        status = EVO_PROJECT_COMMAND_EXIT_CONFIGURATION;
    }
    if (status == EVO_PROJECT_COMMAND_EXIT_SUCCESS && replay && checkpoint != NULL &&
        (checkpoint_size != journal_size || memcmp(checkpoint, journal, journal_size) != 0)) {
        status = evo_product_mismatch("the checkpoint's evaluation journal");
    }
    if (status == EVO_PROJECT_COMMAND_EXIT_SUCCESS && (journal != NULL || checkpoint != NULL) &&
        !evo_product_journal_load(&run->engine, journal != NULL ? journal : checkpoint, journal != NULL ? journal_size : checkpoint_size)) {
        (void)fprintf(stderr, "evo: evidence: the evaluation journal is invalid\n");
        status = EVO_PROJECT_COMMAND_EXIT_CONFIGURATION;
    }
    evo_project_release(journal);
    evo_project_release(checkpoint);
    return status;
}

static int evo_product_write_search(evo_product_evolution_t *run)
{
    evo_candidate_buffer_t journal = {0};
    int directory = -1;
    const bool success =
        mkdirat(run->stage->directory_fd, "search", 0700) == 0 &&
        (directory = evo_product_open_relative(run->stage->directory_fd, "search", true)) >= 0 &&
        evo_product_journal_format(&run->engine, &journal) &&
        evo_product_write(directory, "evaluations.json", journal.bytes, journal.size) &&
        evo_product_write(directory, "search.json", run->search.canonical_json, run->search.canonical_json_size) &&
        evo_product_write(directory, "search.md", run->search.audit_markdown, run->search.audit_markdown_size) &&
        fsync(directory) == 0;

    if (directory >= 0) {
        (void)close(directory);
    }
    evo_candidate_buffer_close(&journal);
    return success ? EVO_PROJECT_COMMAND_EXIT_SUCCESS : EVO_PROJECT_COMMAND_EXIT_INTERNAL;
}

/* Keep a finalist's recipe and transformations beside its native evidence and
 * drop its build workspace. */
static int evo_product_settle_finalist(evo_product_evolution_t *run, const char *name)
{
    const int stage = run->stage->directory_fd;
    const evo_product_trial_t *trial = &run->trial;
    int directory;
    int transformations = -1;
    bool success = mkdirat(stage, name, 0700) == 0 || trial->candidate.private_owner != NULL;

    directory = success ? evo_product_open_relative(stage, name, true) : -1;
    success = directory >= 0 && evo_product_remove_tree(directory, "candidate") &&
              evo_product_write(directory, "recipe.json", run->recipe.canonical_json, run->recipe.canonical_json_size) &&
              evo_product_write(directory, "recipe.md", run->recipe.audit_markdown, run->recipe.audit_markdown_size) &&
              mkdirat(directory, "transformations", 0700) == 0;
    if (success) {
        transformations = evo_product_open_relative(directory, "transformations", true);
        success = transformations >= 0;
    }
    for (size_t index = 0U; success && index < trial->application_count; index += 1U) {
        const evo_project_transformation_application_t *application = &trial->applications[index];
        char machine[32];
        char human[32];

        success = evo_project_format(machine, sizeof(machine), "%02zu.json", index) > 0 &&
                  evo_project_format(human, sizeof(human), "%02zu.md", index) > 0 &&
                  evo_product_write(transformations, machine, application->canonical_json, application->canonical_json_size) &&
                  evo_product_write(transformations, human, application->audit_markdown, application->audit_markdown_size);
    }
    if (transformations >= 0) {
        success = fsync(transformations) == 0 && success;
        (void)close(transformations);
    }
    if (directory >= 0) {
        success = fsync(directory) == 0 && success;
        (void)close(directory);
    }
    return success ? EVO_PROJECT_COMMAND_EXIT_SUCCESS : EVO_PROJECT_COMMAND_EXIT_INTERNAL;
}

/* Rebuild a journaled recipe and give it a fresh finalist trial. */
static int evo_product_confirm(evo_product_evolution_t *run, const evo_product_evaluation_t *entry, const char *name, uint64_t risk)
{
    int status;

    evo_product_trial_destroy(&run->trial);
    evo_project_recipe_destroy(&run->recipe);
    if (evo_project_recipe_decode(&run->engine.recipe_context, entry->genome, entry->genome_size, &run->recipe) != EVO_PROJECT_RECIPE_SUCCESS ||
        strcmp(run->recipe.recipe_fingerprint, entry->recipe) != 0) {
        return EVO_PROJECT_COMMAND_EXIT_INTERNAL;
    }
    status = evo_product_trial_run(&run->engine, &run->recipe, true, name, &run->trial);
    if (status != EVO_PROJECT_COMMAND_EXIT_SUCCESS) {
        return status;
    }
    if (run->trial.reason[0] == '\0' && !evo_product_sign_test_passes(&run->trial.sign_test, risk)) {
        (void)evo_project_format(run->trial.reason, sizeof(run->trial.reason), "confirmation:sign-test-%llu-of-%llu",
                                 (unsigned long long)run->trial.sign_test.wins, (unsigned long long)run->trial.sign_test.pairs);
    }
    return evo_product_settle_finalist(run, name);
}

/* The best measured recipe that was not tried yet and beat the baseline. */
static const evo_product_evaluation_t *evo_product_next_finalist(const evo_product_evolution_t *run)
{
    const evo_product_evaluation_t *best = NULL;

    for (size_t index = 0U; index < run->engine.journal_count; index += 1U) {
        const evo_product_evaluation_t *entry = &run->engine.journal[index];
        bool tried = !entry->measured || entry->genome == NULL || entry->fitness.performance <= 0.0;

        for (size_t other = 0U; !tried && other < run->disqualified_count; other += 1U) {
            tried = strcmp(run->disqualified[other].recipe, entry->recipe) == 0;
        }
        if (!tried && (best == NULL || entry->fitness.total > best->fitness.total)) {
            best = entry;
        }
    }
    return best;
}

static int evo_product_select_champion(evo_product_evolution_t *run)
{
    const int stage = run->stage->directory_fd;

    while (run->disqualified_count < EVO_PRODUCT_MAX_FINALISTS) {
        const evo_product_evaluation_t *entry = evo_product_next_finalist(run);
        evo_product_disqualified_t *lost = &run->disqualified[run->disqualified_count];

        if (entry == NULL) {
            break;
        }
        const int status = evo_product_confirm(run, entry, "finalist", EVO_PRODUCT_CONFIRMATION_RISK);
        if (status != EVO_PROJECT_COMMAND_EXIT_SUCCESS) {
            return status;
        }
        if (run->trial.reason[0] == '\0') {
            return renameat(stage, "finalist", stage, EVO_PRODUCT_CHAMPION_NAME) == 0 ? EVO_PROJECT_COMMAND_EXIT_SUCCESS
                                                                                      : EVO_PROJECT_COMMAND_EXIT_INTERNAL;
        }
        (void)fprintf(stderr, "evo: finalist %s disqualified: %s\n", entry->recipe, run->trial.reason);
        if (evo_project_format(lost->recipe, sizeof(lost->recipe), "%s", entry->recipe) < 0 ||
            evo_project_format(lost->candidate, sizeof(lost->candidate), "%s", run->trial.candidate.candidate_fingerprint) < 0 ||
            evo_project_format(lost->reason, sizeof(lost->reason), "%s", run->trial.reason) < 0 ||
            evo_project_format(lost->path, sizeof(lost->path), "disqualified/%zu", run->disqualified_count) < 0 ||
            (run->disqualified_count == 0U && mkdirat(stage, "disqualified", 0700) != 0) ||
            renameat(stage, "finalist", stage, lost->path) != 0) {
            return EVO_PROJECT_COMMAND_EXIT_INTERNAL;
        }
        run->disqualified_count += 1U;
    }
    (void)fprintf(stderr, "evo: no candidate passed the confirmation run (%zu evaluated, %zu finalists)\n",
                  run->engine.journal_count, run->disqualified_count);
    return EVO_PROJECT_COMMAND_EXIT_NO_ELIGIBLE_CHAMPION;
}

/* Reproduce the recorded champion from the journal and check it again. */
static int evo_product_reproduce_champion(evo_product_evolution_t *run)
{
    static const uint64_t single_risk = 20U;
    const evo_product_evaluation_t *entry = NULL;
    char recipe[EVO_PROJECT_FINGERPRINT_TEXT_SIZE];
    size_t identities;
    size_t policies;
    int status;

    if (!evo_product_same_file(run, "search/search.json", run->search.canonical_json, run->search.canonical_json_size)) {
        return evo_product_mismatch("the search lineage");
    }
    if (!evo_product_member(&run->envelope, 0U, "identities", &identities) ||
        !evo_product_member(&run->envelope, 0U, "policies", &policies) ||
        !evo_product_string(&run->envelope, identities, "recipe_fingerprint", recipe, sizeof(recipe))) {
        return EVO_PROJECT_COMMAND_EXIT_CONFIGURATION;
    }
    for (size_t index = 0U; index < run->engine.journal_count; index += 1U) {
        if (strcmp(run->engine.journal[index].recipe, recipe) == 0 && run->engine.journal[index].genome != NULL) {
            entry = &run->engine.journal[index];
        }
    }
    if (entry == NULL) {
        return evo_product_mismatch("the champion recipe");
    }
    status = evo_product_confirm(run, entry, EVO_PRODUCT_CHAMPION_NAME, single_risk);
    if (status != EVO_PROJECT_COMMAND_EXIT_SUCCESS) {
        return status;
    }
    if (!evo_product_same_file(run, "champion/recipe.json", run->recipe.canonical_json, run->recipe.canonical_json_size)) {
        return evo_product_mismatch("the champion recipe");
    }
    for (size_t index = 0U; index < run->trial.application_count; index += 1U) {
        char path[64];

        if (evo_project_format(path, sizeof(path), "champion/transformations/%02zu.json", index) < 0 ||
            !evo_product_same_file(run, path, run->trial.applications[index].canonical_json, run->trial.applications[index].canonical_json_size)) {
            return evo_product_mismatch("a champion transformation");
        }
    }
    if (run->trial.candidate.private_owner == NULL ||
        !evo_product_string_is(&run->envelope, identities, "candidate_fingerprint", run->trial.candidate.candidate_fingerprint) ||
        !evo_product_same_file(run, "champion/candidate.json", run->trial.candidate.canonical_json, run->trial.candidate.canonical_json_size) ||
        !evo_product_same_file(run, "champion/candidate.patch", run->trial.candidate.patch, run->trial.candidate.patch_size)) {
        return evo_product_mismatch("the champion source");
    }
    if (run->trial.reason[0] != '\0') {
        (void)fprintf(stderr, "evo: replay: the champion did not pass again: %s\n", run->trial.reason);
        return EVO_PROJECT_COMMAND_EXIT_REPLAY_MISMATCH;
    }
    if (!evo_product_string_is(&run->envelope, policies, "assurance_fingerprint", run->trial.assurance.policy_fingerprint) ||
        !evo_product_string_is(&run->envelope, policies, "measurement_fingerprint", run->trial.measurement.policy_fingerprint)) {
        return evo_product_mismatch("the assurance or measurement policy");
    }
    return EVO_PROJECT_COMMAND_EXIT_SUCCESS;
}

static int evo_product_publish_evidence(evo_product_evolution_t *run, evo_product_summary_t *summary)
{
    const bool replay = run->request->operation == EVO_PROJECT_COMMAND_REPLAY;
    evo_product_evidence_facts_t facts = {
        .engine = &run->engine,
        .search = &run->search,
        .recipe = &run->recipe,
        .trial = &run->trial,
        .disqualified_count = run->disqualified_count,
        .disqualified = run->disqualified,
        .sign_test_risk = replay ? 20U : EVO_PRODUCT_CONFIRMATION_RISK,
    };

    if (replay) {
        char seal[EVO_PRODUCT_SHA256_TEXT_SIZE];
        char hardware[1024];
        char system[1024];
        size_t environment;

        /* The bundle must not have changed while it was being replayed. */
        if (!evo_product_bundle_verify(run->evidence_fd, seal) || strcmp(seal, run->seal) != 0) {
            return evo_product_mismatch("the bundle's current content");
        }
        facts.replayed_seal = run->seal;
        facts.replayed_same_host = evo_product_member(&run->envelope, 0U, "environment", &environment) &&
                                   evo_product_string(&run->envelope, environment, "hardware", hardware, sizeof(hardware)) &&
                                   evo_product_string(&run->envelope, environment, "operating_system", system, sizeof(system)) &&
                                   strcmp(hardware, run->engine.hardware) == 0 && strcmp(system, run->engine.operating_system) == 0;
    }
    *summary = run->recorded;
    return evo_product_evidence_publish(&facts, run->stage->directory_fd, summary);
}

static int evo_product_evolution_run(evo_product_evolution_t *run, const volatile sig_atomic_t *interrupted, evo_product_summary_t *summary)
{
    const bool replay = run->request->operation == EVO_PROJECT_COMMAND_REPLAY;
    int status = evo_product_open_evidence(run);

    if (status == EVO_PROJECT_COMMAND_EXIT_SUCCESS) {
        status = evo_product_open_checkpoint(run);
    }
    if (status == EVO_PROJECT_COMMAND_EXIT_SUCCESS && replay && !evo_product_providers_match(&run->envelope)) {
        status = evo_product_mismatch("a provider identity, version or capability");
    }
    if (status != EVO_PROJECT_COMMAND_EXIT_SUCCESS) {
        return status;
    }
    const evo_product_session_request_t request = {
        .operation = run->request->operation,
        .manifest = run->request->manifest,
        .input = run->request->input,
        .evidence_path = run->evidence_path,
        .checkpoint = run->request->checkpoint,
        .resume = run->request->resume,
    };
    status = evo_product_session_open(&request, run->stage, interrupted, &run->session);
    if (status != EVO_PROJECT_COMMAND_EXIT_SUCCESS) {
        return status;
    }
    if (!evo_product_disjoint(run->session.input_path, run->evidence_path) ||
        (run->request->checkpoint != NULL && evo_product_path_contains(run->session.input_path, run->checkpoint.output_path))) {
        (void)fprintf(stderr, "evo: configuration: input must be disjoint from the evidence and checkpoint\n");
        return EVO_PROJECT_COMMAND_EXIT_CONFIGURATION;
    }
    if (strcmp(run->session.baseline.baseline_fingerprint, run->recorded.baseline) != 0 ||
        strcmp(run->session.analysis.analysis_fingerprint, run->recorded.analysis) != 0) {
        if (replay) {
            return evo_product_mismatch("the manifest, source or analysis toolchain");
        }
        (void)fprintf(stderr, "evo: evidence: the analysis does not describe this manifest, source and toolchain; run analyze again\n");
        return EVO_PROJECT_COMMAND_EXIT_CONFIGURATION;
    }
    status = evo_product_engine_open(&run->session, &run->engine);
    if (status == EVO_PROJECT_COMMAND_EXIT_SUCCESS) {
        run->engine.journal_only = replay;
        status = evo_product_load_journal(run);
    }
    if (status == EVO_PROJECT_COMMAND_EXIT_SUCCESS && !replay && run->request->checkpoint != NULL) {
        run->engine.checkpoint = &run->checkpoint;
        status = run->request->resume ? status : evo_product_checkpoint_save(&run->engine);
    }
    if (status == EVO_PROJECT_COMMAND_EXIT_SUCCESS) {
        status = evo_product_search(&run->engine, &run->search);
    }
    if (status == EVO_PROJECT_COMMAND_EXIT_SUCCESS) {
        status = evo_product_write_search(run);
    }
    if (status == EVO_PROJECT_COMMAND_EXIT_SUCCESS) {
        status = replay ? evo_product_reproduce_champion(run) : evo_product_select_champion(run);
    }
    if (status == EVO_PROJECT_COMMAND_EXIT_SUCCESS && !evo_product_remove_tree(run->stage->directory_fd, "work")) {
        status = EVO_PROJECT_COMMAND_EXIT_INTERNAL;
    }
    return status == EVO_PROJECT_COMMAND_EXIT_SUCCESS ? evo_product_publish_evidence(run, summary) : status;
}

int evo_product_execute_evolution(const evo_product_evolution_request_t *request, evo_product_stage_t *stage,
                                  const volatile sig_atomic_t *interrupted, evo_product_summary_t *summary)
{
    evo_product_evolution_t *run = evo_project_allocate_zeroed(1U, sizeof(*run));
    int status;

    if (run == NULL) {
        return EVO_PROJECT_COMMAND_EXIT_RESOURCE;
    }
    run->request = request;
    run->stage = stage;
    run->evidence_fd = -1;
    run->checkpoint = (evo_product_stage_t){.parent_fd = -1, .directory_fd = -1};
    status = evo_product_evolution_run(run, interrupted, summary);
    evo_product_trial_destroy(&run->trial);
    evo_project_recipe_destroy(&run->recipe);
    evo_project_search_destroy(&run->search);
    evo_product_engine_close(&run->engine);
    evo_product_session_close(&run->session);
    evo_product_document_destroy(&run->envelope);
    (void)evo_product_stage_destroy(&run->checkpoint);
    if (run->evidence_fd >= 0) {
        (void)close(run->evidence_fd);
    }
    evo_project_release(run);
    return status;
}
