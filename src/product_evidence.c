#define _POSIX_C_SOURCE 200809L

#include "internal/product_evidence.h"
#include "internal/project_provider.h"
#include "internal/project_runtime.h"

#include <errno.h>
#include <inttypes.h>
#include <stdio.h>
#include <string.h>

#if defined(__cppcheck__)
/* Standalone source scans do not import frontend -D string definitions. */
#undef EVO_PRODUCT_VERSION
#define EVO_PRODUCT_VERSION "source-analysis-only"
#endif
#ifndef EVO_PRODUCT_VERSION
#error "The build frontend must define EVO_PRODUCT_VERSION"
#endif

static const char *const evo_product_claims[] = {
    "The champion is the best verified candidate found within the recorded bounded search.",
    "On the recorded host and workload, the champion ran faster than the baseline in a confirmation run separate from the search.",
    "Every declared build and correctness command passed on the champion, and Clang accepted each changed translation unit."};

static const char *const evo_product_limitations[] = {
    "The result applies to the recorded source, toolchain, host and workload. It is not a claim about other machines, inputs or compilers.",
    "The search is bounded and seeded. It does not show that no better program exists.",
    "Correctness evidence is limited to the project's own declared commands and the transformation's checked preconditions.",
    "Timing includes the sandbox start-up of each run and has a resolution of about 10 milliseconds, so it suits workloads of 100 milliseconds or more. Peak memory is not measured.",
    "FNV labels are diagnostic identities. SHA256SUMS detects changed bytes but is not a signature.",
    "The project's toolchain names are as declared in its manifest; the built programs are bound by SHA-256."};

typedef struct evo_product_writer {
    evo_candidate_buffer_t buffer;
    bool success;
} evo_product_writer_t;

static void evo_product_text(evo_product_writer_t *writer, const char *text)
{
    writer->success = writer->success && evo_candidate_buffer_append_text(&writer->buffer, text);
}

static void evo_product_quoted(evo_product_writer_t *writer, const char *text)
{
    writer->success = writer->success && evo_candidate_buffer_append_json_string(&writer->buffer, text);
}

static void evo_product_count(evo_product_writer_t *writer, uint64_t value)
{
    writer->success = writer->success && evo_candidate_buffer_append_u64(&writer->buffer, value);
}

/* Prefix is the literal text that opens the member, such as ",\"name\":". */
static void evo_product_string_member(evo_product_writer_t *writer, const char *prefix, const char *value)
{
    evo_product_text(writer, prefix);
    evo_product_quoted(writer, value);
}

static void evo_product_count_member(evo_product_writer_t *writer, const char *prefix, uint64_t value)
{
    evo_product_text(writer, prefix);
    evo_product_count(writer, value);
}

static void evo_product_text_array(evo_product_writer_t *writer, const char *prefix, const char *const *values, size_t count)
{
    evo_product_text(writer, prefix);
    for (size_t index = 0U; index < count; index += 1U) {
        evo_product_text(writer, index == 0U ? "" : ",");
        evo_product_quoted(writer, values[index]);
    }
    evo_product_text(writer, "]");
}

static void evo_product_write_providers(evo_product_writer_t *writer)
{
    evo_product_text(writer, ",\"providers\":[");
    for (size_t index = 0U; index < evo_project_provider_registry_count(); index += 1U) {
        const evo_project_provider_record_t *provider = evo_project_provider_registry_at(index);

        evo_product_string_member(writer, index == 0U ? "{\"identity\":" : ",{\"identity\":", provider->identity);
        evo_product_count_member(writer, ",\"implementation_version\":", provider->implementation_version);
        evo_product_count_member(writer, ",\"capabilities\":", provider->capabilities);
        evo_product_text(writer, "}");
    }
    evo_product_text(writer, "]");
}

/* An edit records its position in the baseline. In the champion it moves by what
   earlier edits of the same file added or removed. */
static uint64_t evo_product_champion_start(const evo_product_trial_t *trial, size_t selected)
{
    const evo_project_transformation_application_t *application = &trial->applications[selected];
    uint64_t start = (uint64_t)application->edit.before_start;
    uint64_t removed = 0U;

    for (size_t index = 0U; index < trial->application_count; index += 1U) {
        const evo_project_transformation_application_t *other = &trial->applications[index];

        if (strcmp(other->target.file, application->target.file) == 0 &&
            other->edit.before_start < application->edit.before_start) {
            start += (uint64_t)other->edit.replacement_size;
            removed += (uint64_t)(other->edit.before_end - other->edit.before_start);
        }
    }
    return start - removed;
}

static void evo_product_write_changes(evo_product_writer_t *writer, const evo_product_trial_t *trial)
{
    evo_product_text(writer, ",\"changes\":[");
    for (size_t index = 0U; index < trial->application_count; index += 1U) {
        const evo_project_transformation_application_t *application = &trial->applications[index];
        const uint64_t after_start = evo_product_champion_start(trial, index);
        char path[64];

        writer->success = writer->success &&
                          evo_project_format(path, sizeof(path), EVO_PRODUCT_CHAMPION_NAME "/transformations/%02zu.json", index) > 0;
        evo_product_string_member(writer, index == 0U ? "{\"file\":" : ",{\"file\":", application->target.file);
        evo_product_count_member(writer, ",\"line\":", application->target.line);
        evo_product_count_member(writer, ",\"before_start\":", (uint64_t)application->edit.before_start);
        evo_product_count_member(writer, ",\"before_end\":", (uint64_t)application->edit.before_end);
        evo_product_count_member(writer, ",\"after_start\":", after_start);
        evo_product_count_member(writer, ",\"after_end\":", after_start + (uint64_t)application->edit.replacement_size);
        evo_product_string_member(writer, ",\"transformation\":", application->transformation_identity);
        evo_product_count_member(writer, ",\"transformation_version\":", application->transformation_version);
        evo_product_string_member(writer, ",\"record_identity\":", application->record_identity);
        evo_product_string_member(writer, ",\"application_fingerprint\":", application->application_fingerprint);
        evo_product_string_member(writer, ",\"evidence\":", path);
        evo_product_text(writer, "}");
    }
    evo_product_text(writer, "]");
}

static void evo_product_write_measurement(evo_product_writer_t *writer, const evo_product_evidence_facts_t *facts)
{
    const evo_project_measurement_workload_result_t *workload = &facts->trial->measurement.workloads[0];
    const uint64_t before = workload->baseline.runtime_ns;
    const uint64_t after = workload->candidate.runtime_ns;
    const long double change = before == 0U || after > before
                                   ? 0.0L
                                   : (long double)(before - after) * 1000000.0L / (long double)before;

    evo_product_string_member(writer, ",\"measurement\":{\"workload\":", workload->workload_id);
    evo_product_string_member(writer, ",\"comparison\":", evo_project_measurement_comparison_name(workload->comparison));
    evo_product_count_member(writer, ",\"baseline_median_ns\":", before);
    evo_product_count_member(writer, ",\"champion_median_ns\":", after);
    evo_product_count_member(writer, ",\"improvement_ppm\":", (uint64_t)change);
    evo_product_string_member(writer, ",\"baseline_program\":", facts->engine->baseline_binary);
    evo_product_string_member(writer, ",\"champion_program\":", facts->trial->candidate_binary);
    evo_product_count_member(writer, ",\"sign_test\":{\"pairs\":", facts->trial->sign_test.pairs);
    evo_product_count_member(writer, ",\"wins\":", facts->trial->sign_test.wins);
    evo_product_count_member(writer, ",\"tail_outcomes\":", facts->trial->sign_test.tail);
    evo_product_count_member(writer, ",\"total_outcomes\":", UINT64_C(1) << facts->trial->sign_test.pairs);
    evo_product_count_member(writer, ",\"accepted_risk_denominator\":", facts->sign_test_risk);
    evo_product_text(writer, "}}");
}

static void evo_product_write_envelope(evo_product_writer_t *writer, const evo_product_evidence_facts_t *facts)
{
    const evo_product_engine_t *engine = facts->engine;
    const evo_product_session_t *session = engine->session;
    const evo_project_manifest_t *manifest = &session->manifest;
    const bool replay = facts->replayed_seal != NULL;
    size_t rejected = 0U;

    for (size_t index = 0U; index < engine->journal_count; index += 1U) {
        rejected += engine->journal[index].measured ? 0U : 1U;
    }
    evo_product_string_member(writer, "{\"schema\":", replay ? EVO_PRODUCT_REPLAY_SCHEMA : EVO_PRODUCT_BUNDLE_SCHEMA);
    evo_product_string_member(writer, ",\"schema_version\":1,\"operation\":", replay ? "replay" : "evolve");
    evo_product_string_member(writer, ",\"product_version\":", EVO_PRODUCT_VERSION);
    evo_product_string_member(writer, ",\"decision\":", replay ? "reproduced" : "champion");
    evo_product_string_member(writer, ",\"identities\":{\"manifest\":", manifest->manifest_id);
    evo_product_string_member(writer, ",\"source\":", manifest->source_identity);
    evo_product_string_member(writer, ",\"manifest_fingerprint\":", session->baseline.manifest_fingerprint);
    evo_product_string_member(writer, ",\"baseline_fingerprint\":", session->baseline.baseline_fingerprint);
    evo_product_string_member(writer, ",\"analysis_fingerprint\":", session->analysis.analysis_fingerprint);
    evo_product_string_member(writer, ",\"search_fingerprint\":", facts->search->search_fingerprint);
    evo_product_string_member(writer, ",\"recipe_fingerprint\":", facts->recipe->recipe_fingerprint);
    evo_product_string_member(writer, ",\"candidate_fingerprint\":", facts->trial->candidate.candidate_fingerprint);
    evo_product_string_member(writer, ",\"assurance_fingerprint\":", facts->trial->assurance.assurance_fingerprint);
    evo_product_string_member(writer, ",\"measurement_fingerprint\":", facts->trial->measurement.measurement_fingerprint);
    evo_product_text(writer, "}");
    evo_product_write_providers(writer);
    evo_product_string_member(writer, ",\"policies\":{\"provider\":", EVO_PROJECT_COMMAND_PROVIDER_POLICY_ID);
    evo_product_string_member(writer, ",\"catalogue\":", engine->registry.recipe_catalogue->identity);
    evo_product_count_member(writer, ",\"catalogue_version\":", engine->registry.recipe_catalogue->catalogue_version);
    evo_product_string_member(writer, ",\"search\":", EVO_PRODUCT_SEARCH_POLICY_ID);
    evo_product_string_member(writer, ",\"orchestration\":", EVO_PRODUCT_ORCHESTRATION_POLICY_ID);
    evo_product_string_member(writer, ",\"assurance\":", facts->trial->assurance.policy_id);
    evo_product_string_member(writer, ",\"assurance_fingerprint\":", facts->trial->assurance.policy_fingerprint);
    evo_product_string_member(writer, ",\"measurement\":", facts->trial->measurement.policy_id);
    evo_product_string_member(writer, ",\"measurement_fingerprint\":", facts->trial->measurement.policy_fingerprint);
    evo_product_string_member(writer, "},\"environment\":{\"toolchain\":", engine->toolchain);
    evo_product_string_member(writer, ",\"clang\":", session->compiler_version);
    evo_product_string_member(writer, ",\"hardware\":", engine->hardware);
    evo_product_string_member(writer, ",\"operating_system\":", engine->operating_system);
    evo_product_count_member(writer, "},\"search\":{\"random_seed\":", manifest->search.seed);
    evo_product_count_member(writer, ",\"population\":", (uint64_t)manifest->search.population);
    evo_product_count_member(writer, ",\"generation_limit\":", (uint64_t)manifest->search.generations);
    evo_product_count_member(writer, ",\"generations_completed\":", (uint64_t)facts->search->generations_completed);
    evo_product_count_member(writer, ",\"distinct_recipes\":", (uint64_t)engine->journal_count);
    evo_product_count_member(writer, ",\"rejected_recipes\":", (uint64_t)rejected);
    evo_product_text(writer, "}");
    evo_product_write_measurement(writer, facts);
    evo_product_write_changes(writer, facts->trial);
    evo_product_text(writer, ",\"disqualified_finalists\":[");
    for (size_t index = 0U; index < facts->disqualified_count; index += 1U) {
        const evo_product_disqualified_t *finalist = &facts->disqualified[index];

        evo_product_string_member(writer, index == 0U ? "{\"recipe_fingerprint\":" : ",{\"recipe_fingerprint\":", finalist->recipe);
        evo_product_string_member(writer, ",\"candidate_fingerprint\":", finalist->candidate);
        evo_product_string_member(writer, ",\"reason\":", finalist->reason);
        evo_product_string_member(writer, ",\"evidence\":", finalist->path);
        evo_product_text(writer, "}");
    }
    evo_product_text(writer, "]");
    if (replay) {
        evo_product_string_member(writer, ",\"replayed_bundle\":{\"checksums_sha256\":", facts->replayed_seal);
        evo_product_text(writer, facts->replayed_same_host ? ",\"same_host_identity\":true}" : ",\"same_host_identity\":false}");
    }
    evo_product_text_array(writer, ",\"claims\":[", evo_product_claims, sizeof(evo_product_claims) / sizeof(evo_product_claims[0]));
    evo_product_text_array(writer, ",\"limitations\":[", evo_product_limitations, sizeof(evo_product_limitations) / sizeof(evo_product_limitations[0]));
    evo_product_text(writer, ",\"source_modified\":false,\"universal_improvement_claim\":false,\"globally_optimal_claim\":false}\n");
}

/* Text from an envelope can be shown in Markdown code spans only without
 * backticks or line breaks. */
static bool evo_product_code_safe(const char *text)
{
    return strpbrk(text, "`\r\n") == NULL;
}

static int evo_product_project(const evo_product_document_t *document, evo_product_summary_t *summary)
{
    char operation[16];
    char decision[16];
    char version[64];
    char workload[1024];
    char hardware[1024];
    char toolchain[8192];
    char recipe[EVO_PROJECT_FINGERPRINT_TEXT_SIZE];
    char candidate[EVO_PROJECT_FINGERPRINT_TEXT_SIZE];
    size_t identities;
    size_t environment;
    size_t measurement;
    size_t sign_test;
    size_t changes;
    size_t disqualified;
    uint64_t before;
    uint64_t after;
    uint64_t improvement;
    uint64_t pairs;
    uint64_t wins;
    evo_product_writer_t machine = {.success = true};
    evo_product_writer_t human = {.success = true};
    char line[4096];

    if (!evo_product_string(document, 0U, "operation", operation, sizeof(operation)) ||
        !evo_product_string(document, 0U, "decision", decision, sizeof(decision)) ||
        !evo_product_string(document, 0U, "product_version", version, sizeof(version)) ||
        !evo_product_member(document, 0U, "identities", &identities) ||
        !evo_product_string(document, identities, "recipe_fingerprint", recipe, sizeof(recipe)) ||
        !evo_product_string(document, identities, "candidate_fingerprint", candidate, sizeof(candidate)) ||
        !evo_product_member(document, 0U, "environment", &environment) ||
        !evo_product_string(document, environment, "hardware", hardware, sizeof(hardware)) ||
        !evo_product_string(document, environment, "toolchain", toolchain, sizeof(toolchain)) ||
        !evo_product_member(document, 0U, "measurement", &measurement) ||
        !evo_product_string(document, measurement, "workload", workload, sizeof(workload)) ||
        !evo_product_number(document, measurement, "baseline_median_ns", &before) ||
        !evo_product_number(document, measurement, "champion_median_ns", &after) ||
        !evo_product_number(document, measurement, "improvement_ppm", &improvement) ||
        !evo_product_member(document, measurement, "sign_test", &sign_test) ||
        !evo_product_number(document, sign_test, "pairs", &pairs) ||
        !evo_product_number(document, sign_test, "wins", &wins) ||
        !evo_product_member(document, 0U, "changes", &changes) || document->tokens[changes].type != EVO_PROJECT_JSON_ARRAY ||
        !evo_product_member(document, 0U, "disqualified_finalists", &disqualified) ||
        document->tokens[disqualified].type != EVO_PROJECT_JSON_ARRAY ||
        !evo_product_code_safe(version) || !evo_product_code_safe(workload) || !evo_product_code_safe(hardware) ||
        !evo_product_code_safe(toolchain)) {
        return EVO_PROJECT_COMMAND_EXIT_CONFIGURATION;
    }
    machine.success = evo_candidate_buffer_open(&machine.buffer, 65536U);
    evo_product_string_member(&machine, "{\"schema\":", "catalyst.evo.evolution-summary.v1");
    evo_product_string_member(&machine, ",\"operation\":", operation);
    evo_product_string_member(&machine, ",\"product_version\":", version);
    evo_product_string_member(&machine, ",\"decision\":", decision);
    evo_product_string_member(&machine, ",\"baseline_fingerprint\":", summary->baseline);
    evo_product_string_member(&machine, ",\"analysis_fingerprint\":", summary->analysis);
    evo_product_string_member(&machine, ",\"recipe_fingerprint\":", recipe);
    evo_product_string_member(&machine, ",\"candidate_fingerprint\":", candidate);
    evo_product_string_member(&machine, ",\"workload\":", workload);
    evo_product_count_member(&machine, ",\"changes\":", (uint64_t)document->tokens[changes].child_count);
    evo_product_count_member(&machine, ",\"disqualified_finalists\":", (uint64_t)document->tokens[disqualified].child_count);
    evo_product_count_member(&machine, ",\"baseline_median_ns\":", before);
    evo_product_count_member(&machine, ",\"champion_median_ns\":", after);
    evo_product_count_member(&machine, ",\"improvement_ppm\":", improvement);
    evo_product_count_member(&machine, ",\"sign_test_pairs\":", pairs);
    evo_product_count_member(&machine, ",\"sign_test_wins\":", wins);
    evo_product_text(&machine, ",\"derived_projection\":true,\"universal_improvement_claim\":false,\"globally_optimal_claim\":false}\n");

    human.success = evo_candidate_buffer_open(&human.buffer, 262144U);
    evo_product_text(&human, strcmp(operation, "replay") == 0 ? "# EVO replay\n\n" : "# EVO evolution\n\n");
    const int written = evo_project_format(line, sizeof(line),
                                           "The change in `champion/candidate.patch` took %" PRIu64 ".%01" PRIu64 "%% less time than the baseline.\n\n"
                                           "| Measured | Value |\n|---|---|\n"
                                           "| Baseline median | %" PRIu64 " ns |\n| Champion median | %" PRIu64 " ns |\n"
                                           "| Paired runs the champion won | %" PRIu64 " of %" PRIu64 " |\n"
                                           "| Workload | `%s` |\n| Hardware | `%s` |\n",
                                           improvement / 10000U, (improvement / 1000U) % 10U, before, after, wins, pairs, workload, hardware);
    human.success = human.success && written > 0 && (size_t)written < sizeof(line);
    evo_product_text(&human, line);
    evo_product_text(&human, "| Toolchain | `");
    evo_product_text(&human, toolchain);
    evo_product_text(&human, "` |\n| Baseline identity | `");
    evo_product_text(&human, summary->baseline);
    evo_product_text(&human, "` |\n| Champion identity | `");
    evo_product_text(&human, candidate);
    evo_product_text(&human, "` |\n\n## What this shows\n\n");
    for (size_t index = 0U; index < sizeof(evo_product_claims) / sizeof(evo_product_claims[0]); index += 1U) {
        evo_product_text(&human, "- ");
        evo_product_text(&human, evo_product_claims[index]);
        evo_product_text(&human, "\n");
    }
    evo_product_text(&human, "\n## Limits\n\n");
    for (size_t index = 0U; index < sizeof(evo_product_limitations) / sizeof(evo_product_limitations[0]); index += 1U) {
        evo_product_text(&human, "- ");
        evo_product_text(&human, evo_product_limitations[index]);
        evo_product_text(&human, "\n");
    }
    evo_product_text(&human, "\nThis page is derived from `evidence.json`, which is the authority.\n");
    if (!machine.success || !human.success) {
        evo_candidate_buffer_close(&machine.buffer);
        evo_candidate_buffer_close(&human.buffer);
        return EVO_PROJECT_COMMAND_EXIT_RESOURCE;
    }
    summary->projection = machine.buffer.bytes;
    summary->report = human.buffer.bytes;
    return EVO_PROJECT_COMMAND_EXIT_SUCCESS;
}

static bool evo_product_envelope_valid(const evo_product_document_t *document, const evo_product_summary_t *native)
{
    static const char *const keys[] = {
        "schema", "schema_version", "operation", "product_version", "decision", "identities", "providers", "policies",
        "environment", "search", "measurement", "changes", "disqualified_finalists", "claims", "limitations",
        "source_modified", "universal_improvement_claim", "globally_optimal_claim", "replayed_bundle"};
    static const char *const denied[] = {"source_modified", "universal_improvement_claim", "globally_optimal_claim"};
    const size_t count = sizeof(keys) / sizeof(keys[0]);
    const bool bundle = evo_product_string_is(document, 0U, "schema", EVO_PRODUCT_BUNDLE_SCHEMA) &&
                        evo_product_string_is(document, 0U, "operation", "evolve") &&
                        evo_product_string_is(document, 0U, "decision", "champion");
    const bool replay = evo_product_string_is(document, 0U, "schema", EVO_PRODUCT_REPLAY_SCHEMA) &&
                        evo_product_string_is(document, 0U, "operation", "replay") &&
                        evo_product_string_is(document, 0U, "decision", "reproduced");
    uint64_t version = 0U;
    size_t identities;
    size_t member;

    if (bundle == replay ||
        !evo_project_json_object_has_only(document->text, document->tokens, document->count, 0U, keys, replay ? count : count - 1U)) {
        return false;
    }
    for (size_t index = 0U; index < (replay ? count : count - 1U); index += 1U) {
        if (!evo_product_member(document, 0U, keys[index], &member)) {
            return false;
        }
    }
    for (size_t index = 0U; index < sizeof(denied) / sizeof(denied[0]); index += 1U) {
        bool value = true;

        if (!evo_product_boolean(document, 0U, denied[index], &value) || value) {
            return false;
        }
    }
    return evo_product_number(document, 0U, "schema_version", &version) && version == 1U &&
           evo_product_member(document, 0U, "identities", &identities) &&
           evo_product_string_is(document, identities, "baseline_fingerprint", native->baseline) &&
           evo_product_string_is(document, identities, "analysis_fingerprint", native->analysis);
}

int evo_product_evidence_read(int root, const evo_product_summary_t *native, evo_product_document_t *document)
{
    if (!evo_product_document_read(root, EVO_PRODUCT_EVIDENCE_NAME, document)) {
        return errno == ENOMEM || errno == EFBIG ? EVO_PROJECT_COMMAND_EXIT_RESOURCE : EVO_PROJECT_COMMAND_EXIT_CONFIGURATION;
    }
    if (!evo_product_envelope_valid(document, native)) {
        (void)fprintf(stderr, "evo: evidence: unsupported or inconsistent evidence envelope\n");
        return EVO_PROJECT_COMMAND_EXIT_CONFIGURATION;
    }
    return EVO_PROJECT_COMMAND_EXIT_SUCCESS;
}

int evo_product_evidence_publish(const evo_product_evidence_facts_t *facts, int directory_fd, evo_product_summary_t *summary)
{
    evo_product_writer_t writer = {.success = true};
    evo_product_document_t document = {0};
    int status;

    writer.success = evo_candidate_buffer_open(&writer.buffer, 1048576U);
    evo_product_write_envelope(&writer, facts);
    if (!writer.success ||
        !evo_product_write(directory_fd, EVO_PRODUCT_EVIDENCE_NAME, writer.buffer.bytes, writer.buffer.size)) {
        evo_candidate_buffer_close(&writer.buffer);
        return EVO_PROJECT_COMMAND_EXIT_INTERNAL;
    }
    evo_candidate_buffer_close(&writer.buffer);
    /* The projections come from the written bytes, exactly as a later report
     * will derive them. */
    status = evo_product_evidence_read(directory_fd, summary, &document);
    if (status == EVO_PROJECT_COMMAND_EXIT_SUCCESS) {
        status = evo_product_project(&document, summary);
    }
    evo_product_document_destroy(&document);
    return status;
}

int evo_product_evidence_report(int root, evo_product_summary_t *summary)
{
    char seal[EVO_PRODUCT_SHA256_TEXT_SIZE];
    evo_product_document_t document = {0};
    int status;

    if (!evo_product_bundle_verify(root, seal)) {
        (void)fprintf(stderr, "evo: evidence: a file is missing, added or changed since the bundle was sealed\n");
        return EVO_PROJECT_COMMAND_EXIT_CONFIGURATION;
    }
    status = evo_product_evidence_read(root, summary, &document);
    if (status == EVO_PROJECT_COMMAND_EXIT_SUCCESS) {
        status = evo_product_project(&document, summary);
    }
    evo_product_document_destroy(&document);
    return status;
}
