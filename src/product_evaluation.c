#define _GNU_SOURCE

#include "internal/product_evaluation.h"
#include "internal/project_fingerprint.h"
#include "internal/project_orchestration_checkpoint.h"
#include "internal/project_provider.h"
#include "internal/project_runtime.h"
#include "internal/project_search_orchestration.h"

#include <errno.h>
#include <fcntl.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/utsname.h>
#include <unistd.h>

#define EVO_PRODUCT_MAX_RECORDS 4U
#define EVO_PRODUCT_GENOME_BYTES 65536U
#define EVO_PRODUCT_MAX_EVALUATIONS 4096U
#define EVO_PRODUCT_CORE_BYTES 1073741824U
#define EVO_PRODUCT_AST_OUTPUT_BYTES 134217728U
#define EVO_PRODUCT_DECLARED_PROFILE "declared-build"
#define EVO_PRODUCT_FRONTEND_PROFILE "clang-frontend"

typedef char evo_product_name_t[48];

static bool evo_product_copy(char *output, size_t capacity, const char *value)
{
    const int written = evo_project_format(output, capacity, "%s", value);

    return written >= 0 && (size_t)written < capacity;
}

static void evo_product_reason(evo_product_trial_t *trial, const char *step, const char *detail)
{
    (void)evo_project_format(trial->reason, sizeof(trial->reason), "%s:%s", step, detail);
}

/* Text for machine evidence: one line, printable, never empty. */
static void evo_product_single_line(char *text, size_t capacity, const char *fallback)
{
    size_t length = 0U;

    while (length + 1U < capacity && text[length] != '\0' && text[length] != '\n') {
        if ((unsigned char)text[length] < 0x20U || (unsigned char)text[length] >= 0x7fU) {
            text[length] = ' ';
        }
        length += 1U;
    }
    text[length] = '\0';
    if (length == 0U) {
        (void)evo_product_copy(text, capacity, fallback);
    }
}

static bool evo_product_host_identity(evo_product_engine_t *engine)
{
    struct utsname host;
    char model[256] = "";
    char line[512];
    FILE *stream;

    if (uname(&host) != 0) {
        return false;
    }
    stream = fopen("/proc/cpuinfo", "re");
    while (stream != NULL && fgets(line, sizeof(line), stream) != NULL) {
        const char *value = strchr(line, ':');

        if (strncmp(line, "model name", 10U) == 0 && value != NULL && value[1] == ' ') {
            (void)evo_project_format(model, sizeof(model), "%s", value + 2);
            break;
        }
    }
    if (stream != NULL) {
        (void)fclose(stream);
    }
    evo_product_single_line(model, sizeof(model), "unreported-model");
    const int hardware = evo_project_format(engine->hardware, sizeof(engine->hardware), "%s; %s", host.machine, model);
    /* The node name is deliberately not recorded. */
    const int system = evo_project_format(engine->operating_system, sizeof(engine->operating_system), "%s %s",
                                          host.sysname, host.release);
    return hardware > 0 && (size_t)hardware < sizeof(engine->hardware) &&
           system > 0 && (size_t)system < sizeof(engine->operating_system);
}

static char *evo_product_toolchain_identity(const evo_product_session_t *session)
{
    evo_candidate_buffer_t text = {0};
    bool success = evo_candidate_buffer_open(&text, 65536U);

    for (size_t index = 0U; success && index < session->manifest.toolchain_count; index += 1U) {
        success = evo_candidate_buffer_append_text(&text, session->manifest.toolchains[index].name) &&
                  evo_candidate_buffer_append_text(&text, "=") &&
                  evo_candidate_buffer_append_text(&text, session->manifest.toolchains[index].identity) &&
                  evo_candidate_buffer_append_text(&text, "; ");
    }
    success = success && evo_candidate_buffer_append_text(&text, "analysis=") &&
              evo_candidate_buffer_append_text(&text, session->compiler_version);
    if (!success) {
        evo_candidate_buffer_close(&text);
        return NULL;
    }
    return text.bytes;
}

static char *evo_product_join(const char *left, const char *middle, const char *right)
{
    const size_t capacity = strlen(left) + strlen(middle) + strlen(right) + 5U;
    char *text = evo_project_allocate_zeroed(capacity, sizeof(*text));

    if (text != NULL) {
        (void)evo_project_format(text, capacity, "%s; %s; %s", left, middle, right);
    }
    return text;
}

static bool evo_product_binary_digest(const char *workspace, const char *path, char digest[72])
{
    char absolute[EVO_PRODUCT_PATH_BYTES];
    char hexadecimal[EVO_PRODUCT_SHA256_TEXT_SIZE];
    struct stat metadata;
    const int written = path[0] == '/' ? evo_project_format(absolute, sizeof(absolute), "%s", path)
                                       : evo_project_format(absolute, sizeof(absolute), "%s/%s", workspace, path);
    const int descriptor = written <= 0 || (size_t)written >= sizeof(absolute)
                               ? -1
                               : open(absolute, O_RDONLY | O_CLOEXEC | O_NONBLOCK);
    bool success = descriptor >= 0 && fstat(descriptor, &metadata) == 0 && S_ISREG(metadata.st_mode) &&
                   evo_product_sha256_file(descriptor, hexadecimal);

    if (descriptor >= 0) {
        (void)close(descriptor);
    }
    return success && evo_project_format(digest, 72U, "sha256:%s", hexadecimal) == 71;
}

static int evo_product_sandbox_failure(const evo_product_engine_t *engine, evo_project_sandbox_status_t status,
                                       int fallback)
{
    if (status == EVO_PROJECT_SANDBOX_ERROR_CLEANUP) {
        return EVO_PROJECT_COMMAND_EXIT_INTERNAL;
    }
    if (*engine->session->interrupted != 0 || status == EVO_PROJECT_SANDBOX_ERROR_INTERRUPTED) {
        return EVO_PROJECT_COMMAND_EXIT_INTERRUPTED;
    }
    if (status == EVO_PROJECT_SANDBOX_ERROR_OUT_OF_MEMORY || status == EVO_PROJECT_SANDBOX_ERROR_RESOURCE_LIMIT) {
        return EVO_PROJECT_COMMAND_EXIT_RESOURCE;
    }
    return fallback;
}

static bool evo_product_baseline_files(evo_product_engine_t *engine, int workspace)
{
    const evo_project_baseline_owner_t *owner = engine->session->baseline.private_owner;
    const evo_project_candidate_limits_t limits = {
        .max_string_bytes = 8192U,
        .max_path_bytes = EVO_PRODUCT_PATH_BYTES - 1U,
        .max_files = 65536U,
        .max_file_bytes = 16777216U,
        .max_total_file_bytes = 134217728U,
        .max_edits = 1U,
        .max_patch_bytes = 1U,
        .max_evidence_bytes = 1U,
    };

    for (size_t index = 0U; index < owner->file_count; index += 1U) {
        const evo_project_file_record_t *record = &owner->files[index];
        unsigned char *bytes = NULL;
        size_t size = 0U;
        int descriptor = -1;
        bool success = evo_candidate_read_snapshot_file(owner, record, &limits, &bytes, &size) == EVO_PROJECT_CANDIDATE_SUCCESS &&
                       evo_candidate_open_output_file(workspace, record->path, (mode_t)0600, &descriptor) == EVO_PROJECT_CANDIDATE_SUCCESS &&
                       evo_candidate_write_all(descriptor, bytes, size) == EVO_PROJECT_CANDIDATE_SUCCESS &&
                       fchmod(descriptor, (mode_t)(record->source_mode & 0555U)) == 0;

        if (descriptor >= 0) {
            success = close(descriptor) == 0 && success;
        }
        evo_project_release(bytes);
        if (!success) {
            return false;
        }
    }
    return true;
}

/* Rebuild the captured snapshot once, so both measured subjects are built by
 * the same declared commands below the same private stage. */
static int evo_product_baseline_workspace(evo_product_engine_t *engine)
{
    static const int failures[] = {EVO_PROJECT_COMMAND_EXIT_BASELINE_BUILD, EVO_PROJECT_COMMAND_EXIT_BASELINE_BUILD,
                                   EVO_PROJECT_COMMAND_EXIT_CORRECTNESS};
    evo_product_session_t *session = engine->session;
    const int stage = session->stage->directory_fd;
    const int written = evo_project_format(engine->baseline_workspace, sizeof(engine->baseline_workspace),
                                           "%s/work/baseline", session->stage->stage_path);
    int workspace;
    bool success;

    if (written <= 0 || (size_t)written >= sizeof(engine->baseline_workspace) ||
        mkdirat(stage, "work", 0700) != 0 || mkdirat(stage, "work/baseline", 0700) != 0) {
        return EVO_PROJECT_COMMAND_EXIT_INTERNAL;
    }
    workspace = evo_product_open_relative(stage, "work/baseline", true);
    success = workspace >= 0 && evo_product_baseline_files(engine, workspace);
    if (workspace >= 0) {
        (void)close(workspace);
    }
    if (!success) {
        return EVO_PROJECT_COMMAND_EXIT_INTERNAL;
    }
    for (size_t index = 0U; index < 3U; index += 1U) {
        const evo_project_manifest_command_t *command = &session->manifest.commands[index];
        evo_project_sandbox_result_t result = {0};
        int failure = EVO_PROJECT_COMMAND_EXIT_SUCCESS;

        if (command->argument_count == 0U) {
            continue;
        }
        const evo_project_sandbox_status_t status = evo_product_session_run(
            session, engine->baseline_workspace, command->argument_count,
            (const char *const *)command->arguments, &result);

        if (status != EVO_PROJECT_SANDBOX_SUCCESS) {
            failure = evo_product_sandbox_failure(engine, status, failures[index]);
        } else if (result.resource_exhausted) {
            failure = EVO_PROJECT_COMMAND_EXIT_RESOURCE;
        } else if (!result.completed || result.exit_code != 0) {
            failure = failures[index];
        }
        evo_project_sandbox_result_destroy(&result);
        if (failure != EVO_PROJECT_COMMAND_EXIT_SUCCESS) {
            (void)fprintf(stderr, "evo: baseline: %s failed in the measurement workspace\n", command->stage_id);
            return failure;
        }
    }
    if (!evo_product_binary_digest(engine->baseline_workspace, engine->binary_path, engine->baseline_binary)) {
        (void)fprintf(stderr, "evo: benchmark: the built program %s is missing\n", engine->binary_path);
        return EVO_PROJECT_COMMAND_EXIT_BENCHMARK_INELIGIBLE;
    }
    return EVO_PROJECT_COMMAND_EXIT_SUCCESS;
}

static int evo_product_engine_benchmark(evo_product_engine_t *engine)
{
    const evo_project_manifest_t *manifest = &engine->session->manifest;
    const evo_project_manifest_command_t *benchmark = &manifest->commands[EVO_PROJECT_COMMAND_BENCHMARK - 1];
    const char *program = benchmark->argument_count == 0U ? "" : benchmark->arguments[0];

    if (!manifest->benchmark_required || benchmark->argument_count == 0U) {
        (void)fprintf(stderr, "evo: benchmark: evolution requires a required benchmark command\n");
        return EVO_PROJECT_COMMAND_EXIT_BENCHMARK_INELIGIBLE;
    }
    while (strncmp(program, "./", 2U) == 0) {
        program += 2;
    }
    /* A bare name would measure a system tool, not the project's program. */
    if (strchr(benchmark->arguments[0], '/') == NULL || program[0] == '\0' ||
        !evo_product_copy(engine->binary_path, sizeof(engine->binary_path), program)) {
        (void)fprintf(stderr, "evo: benchmark: the command must start with the path of the built program\n");
        return EVO_PROJECT_COMMAND_EXIT_CONFIGURATION;
    }
    for (size_t index = 0U; index < 3U; index += 1U) {
        const evo_project_manifest_command_t *command = &manifest->commands[index];

        if (command->argument_count > 0U && strchr(command->arguments[0], '=') != NULL) {
            (void)fprintf(stderr, "evo: configuration: a command name may not contain '='\n");
            return EVO_PROJECT_COMMAND_EXIT_CONFIGURATION;
        }
    }
    engine->workload = manifest->workload_count == 1U ? manifest->workloads[0] : "declared-benchmark";
    return EVO_PROJECT_COMMAND_EXIT_SUCCESS;
}

static evo_project_transformation_limits_t evo_product_transformation_limits(void)
{
    return (evo_project_transformation_limits_t){
        .max_string_bytes = 8192U,
        .max_path_bytes = EVO_PRODUCT_PATH_BYTES - 1U,
        .max_source_bytes = 16777216U,
        .max_replacement_bytes = 1048576U,
        .max_parameters = 64U,
        .max_registry_bytes = 1048576U,
        .max_application_bytes = 4194304U,
        .max_audit_bytes = 1048576U,
        .max_total_bytes = 536870912U,
    };
}

int evo_product_engine_open(evo_product_session_t *session, evo_product_engine_t *engine)
{
    const evo_project_transformation_limits_t limits = evo_product_transformation_limits();
    int status;

    engine->session = session;
    status = evo_product_engine_benchmark(engine);
    if (status != EVO_PROJECT_COMMAND_EXIT_SUCCESS) {
        return status;
    }
    engine->toolchain = evo_product_toolchain_identity(session);
    if (engine->toolchain == NULL || !evo_product_host_identity(engine)) {
        return EVO_PROJECT_COMMAND_EXIT_RESOURCE;
    }
    engine->workload_identity = evo_product_join(engine->workload, engine->hardware, engine->operating_system);
    if (engine->workload_identity == NULL ||
        evo_project_transformation_registry_open(&limits, &engine->registry) != EVO_PROJECT_TRANSFORMATION_SUCCESS) {
        return EVO_PROJECT_COMMAND_EXIT_RESOURCE;
    }
    engine->recipe_context = (evo_project_recipe_context_t){
        .baseline = &session->baseline,
        .analysis = &session->analysis,
        .catalogue = engine->registry.recipe_catalogue,
        .limits = {
            .max_string_bytes = 8192U,
            .max_path_bytes = EVO_PRODUCT_PATH_BYTES - 1U,
            .max_catalogue_entries = 64U,
            .max_parameter_schemas = 256U,
            .max_choices = 1024U,
            .max_records = EVO_PRODUCT_MAX_RECORDS,
            .max_parameters_per_record = 64U,
            .max_preconditions_per_record = 64U,
            .max_dependencies_per_record = 64U,
            .max_conflicts_per_record = 64U,
            .max_provenance_records_per_record = 4096U,
            .max_json_tokens = 16384U,
            .max_json_depth = 32U,
            .max_genome_bytes = EVO_PRODUCT_GENOME_BYTES,
            .max_audit_bytes = 1048576U,
            .max_total_bytes = 16777216U,
        },
    };
    return evo_product_baseline_workspace(engine);
}

void evo_product_engine_close(evo_product_engine_t *engine)
{
    for (size_t index = 0U; index < engine->journal_count; index += 1U) {
        evo_project_release(engine->journal[index].genome);
    }
    evo_project_release(engine->journal);
    evo_project_release(engine->toolchain);
    evo_project_release(engine->workload_identity);
    evo_project_transformation_registry_destroy(&engine->registry);
    *engine = (evo_product_engine_t){0};
}

/* ---- journal and checkpoint ---- */

static evo_product_evaluation_t *evo_product_journal_append(evo_product_engine_t *engine)
{
    if (engine->journal_count >= EVO_PRODUCT_MAX_EVALUATIONS) {
        return NULL;
    }
    if (engine->journal_count == engine->journal_capacity) {
        const size_t capacity = engine->journal_capacity == 0U ? 32U : engine->journal_capacity * 2U;
        evo_product_evaluation_t *journal = evo_project_allocate_zeroed(capacity, sizeof(*journal));

        if (journal == NULL) {
            return NULL;
        }
        for (size_t index = 0U; index < engine->journal_count; index += 1U) {
            journal[index] = engine->journal[index];
        }
        evo_project_release(engine->journal);
        engine->journal = journal;
        engine->journal_capacity = capacity;
    }
    evo_product_evaluation_t *entry = &engine->journal[engine->journal_count];
    *entry = (evo_product_evaluation_t){0};
    engine->journal_count += 1U;
    return entry;
}

static const char *const evo_product_fitness_names[] = {
    "correctness", "performance", "memory_use", "reliability", "maintainability", "constraint_penalty", "total"};

static double *evo_product_fitness_member(evo_fitness_t *fitness, size_t index)
{
    double *const members[] = {&fitness->correctness, &fitness->performance, &fitness->memory_use,
                               &fitness->reliability, &fitness->maintainability, &fitness->constraint_penalty,
                               &fitness->total};
    return members[index];
}

static bool evo_product_member_string(evo_candidate_buffer_t *json, const char *name, const char *value)
{
    return evo_candidate_buffer_append_json_string(json, name) && evo_candidate_buffer_append_text(json, ":") &&
           evo_candidate_buffer_append_json_string(json, value);
}

bool evo_product_journal_format(const evo_product_engine_t *engine, evo_candidate_buffer_t *json)
{
    bool success = evo_candidate_buffer_open(json, 4096U + (engine->journal_count * 1024U)) &&
                   evo_candidate_buffer_append_text(json, "{\"schema\":\"" EVO_PRODUCT_JOURNAL_SCHEMA "\",\"schema_version\":1,") &&
                   evo_product_member_string(json, "baseline_fingerprint", engine->session->baseline.baseline_fingerprint) &&
                   evo_candidate_buffer_append_text(json, ",") &&
                   evo_product_member_string(json, "analysis_fingerprint", engine->session->analysis.analysis_fingerprint) &&
                   evo_candidate_buffer_append_text(json, ",\"evaluations\":[");

    for (size_t index = 0U; success && index < engine->journal_count; index += 1U) {
        evo_product_evaluation_t *entry = &engine->journal[index];

        success = evo_candidate_buffer_append_text(json, index == 0U ? "{\"ordinal\":" : ",{\"ordinal\":") &&
                  evo_candidate_buffer_append_size(json, index) && evo_candidate_buffer_append_text(json, ",") &&
                  evo_product_member_string(json, "recipe_fingerprint", entry->recipe) &&
                  evo_candidate_buffer_append_text(json, entry->measured ? ",\"measured\":true," : ",\"measured\":false,") &&
                  evo_product_member_string(json, "reason", entry->reason) && evo_candidate_buffer_append_text(json, ",") &&
                  evo_product_member_string(json, "candidate_fingerprint", entry->candidate) && evo_candidate_buffer_append_text(json, ",") &&
                  evo_product_member_string(json, "assurance_fingerprint", entry->assurance) && evo_candidate_buffer_append_text(json, ",") &&
                  evo_product_member_string(json, "measurement_fingerprint", entry->measurement) &&
                  evo_candidate_buffer_append_text(json, ",\"fitness\":{");
        for (size_t member = 0U; success && member < sizeof(evo_product_fitness_names) / sizeof(evo_product_fitness_names[0]); member += 1U) {
            char number[40];

            /* Shortest exact decimal text: it round-trips to the same double. */
            success = evo_project_format(number, sizeof(number), "%.17g", *evo_product_fitness_member(&entry->fitness, member)) > 0 &&
                      (member == 0U || evo_candidate_buffer_append_text(json, ",")) &&
                      evo_product_member_string(json, evo_product_fitness_names[member], number);
        }
        success = success && evo_candidate_buffer_append_text(json, "}}");
    }
    return success && evo_candidate_buffer_append_text(json, "]}\n");
}

static bool evo_product_journal_fingerprint(const evo_product_document_t *document, size_t object, const char *name,
                                            bool required, char output[EVO_PROJECT_FINGERPRINT_TEXT_SIZE])
{
    return evo_product_string(document, object, name, output, EVO_PROJECT_FINGERPRINT_TEXT_SIZE) &&
           (evo_product_fingerprint(output) || (!required && output[0] == '\0'));
}

static bool evo_product_journal_entry(const evo_product_document_t *document, size_t object, size_t ordinal,
                                      evo_product_evaluation_t *entry)
{
    static const char *const keys[] = {"ordinal", "recipe_fingerprint", "measured", "reason", "candidate_fingerprint",
                                       "assurance_fingerprint", "measurement_fingerprint", "fitness"};
    uint64_t recorded = 0U;
    size_t fitness;

    if (!evo_project_json_object_has_only(document->text, document->tokens, document->count, object, keys, sizeof(keys) / sizeof(keys[0])) ||
        !evo_product_number(document, object, "ordinal", &recorded) || recorded != (uint64_t)ordinal ||
        !evo_product_boolean(document, object, "measured", &entry->measured) ||
        !evo_product_string(document, object, "reason", entry->reason, sizeof(entry->reason)) ||
        entry->measured != (entry->reason[0] == '\0') ||
        !evo_product_journal_fingerprint(document, object, "recipe_fingerprint", true, entry->recipe) ||
        !evo_product_journal_fingerprint(document, object, "candidate_fingerprint", entry->measured, entry->candidate) ||
        !evo_product_journal_fingerprint(document, object, "assurance_fingerprint", entry->measured, entry->assurance) ||
        !evo_product_journal_fingerprint(document, object, "measurement_fingerprint", entry->measured, entry->measurement) ||
        !evo_product_member(document, object, "fitness", &fitness) ||
        !evo_project_json_object_has_only(document->text, document->tokens, document->count, fitness, evo_product_fitness_names,
                                          sizeof(evo_product_fitness_names) / sizeof(evo_product_fitness_names[0]))) {
        return false;
    }
    for (size_t member = 0U; member < sizeof(evo_product_fitness_names) / sizeof(evo_product_fitness_names[0]); member += 1U) {
        char number[40];
        char *end = NULL;

        if (!evo_product_string(document, fitness, evo_product_fitness_names[member], number, sizeof(number)) || number[0] == '\0') {
            return false;
        }
        const double value = strtod(number, &end);
        if (*end != '\0' || !isfinite(value)) {
            return false;
        }
        *evo_product_fitness_member(&entry->fitness, member) = value;
    }
    return true;
}

bool evo_product_journal_load(evo_product_engine_t *engine, const char *json, size_t size)
{
    static const char *const keys[] = {"schema", "schema_version", "baseline_fingerprint", "analysis_fingerprint", "evaluations"};
    evo_product_document_t document = {.text = evo_project_allocate_zeroed(size + 1U, sizeof(char)), .bytes = size};
    evo_candidate_buffer_t canonical = {0};
    uint64_t version = 0U;
    size_t evaluations = 0U;
    bool success = document.text != NULL && engine->journal_count == 0U;

    for (size_t index = 0U; success && index < size; index += 1U) {
        document.text[index] = json[index];
    }
    success = success && evo_product_document_parse(&document, 262144U) &&
              evo_project_json_object_has_only(document.text, document.tokens, document.count, 0U, keys, sizeof(keys) / sizeof(keys[0])) &&
              evo_product_string_is(&document, 0U, "schema", EVO_PRODUCT_JOURNAL_SCHEMA) &&
              evo_product_number(&document, 0U, "schema_version", &version) && version == 1U &&
              evo_product_string_is(&document, 0U, "baseline_fingerprint", engine->session->baseline.baseline_fingerprint) &&
              evo_product_string_is(&document, 0U, "analysis_fingerprint", engine->session->analysis.analysis_fingerprint) &&
              evo_product_member(&document, 0U, "evaluations", &evaluations) &&
              document.tokens[evaluations].type == EVO_PROJECT_JSON_ARRAY;
    if (success) {
        size_t token = evaluations + 1U;

        for (size_t index = 0U; success && index < document.tokens[evaluations].child_count; index += 1U) {
            evo_product_evaluation_t *entry = evo_product_journal_append(engine);

            success = entry != NULL && token < document.count && document.tokens[token].type == EVO_PROJECT_JSON_OBJECT &&
                      evo_product_journal_entry(&document, token, index, entry);
            for (size_t previous = 0U; success && previous < index; previous += 1U) {
                success = strcmp(engine->journal[previous].recipe, engine->journal[index].recipe) != 0;
            }
            token = evo_project_json_next(document.tokens, document.count, token);
        }
    }
    /* Only the exact canonical text is accepted, so a journal has one form. */
    success = success && evo_product_journal_format(engine, &canonical) && canonical.size == size &&
              memcmp(canonical.bytes, json, size) == 0;
    evo_candidate_buffer_close(&canonical);
    evo_product_document_destroy(&document);
    return success;
}

static const evo_project_orchestration_checkpoint_limits_t evo_product_checkpoint_limits = {
    .max_string_bytes = 65536U,
    .max_core_checkpoint_bytes = EVO_PRODUCT_EVIDENCE_BYTES,
    .max_checkpoint_bytes = EVO_PRODUCT_EVIDENCE_BYTES + 1048576U,
};

static evo_project_orchestration_checkpoint_identity_t evo_product_checkpoint_identity(const evo_product_engine_t *engine)
{
    return (evo_project_orchestration_checkpoint_identity_t){
        .baseline_fingerprint = engine->session->baseline.baseline_fingerprint,
        .analysis_fingerprint = engine->session->analysis.analysis_fingerprint,
        .catalogue_identity = engine->registry.recipe_catalogue->identity,
        .catalogue_version = engine->registry.recipe_catalogue->catalogue_version,
        .recipe_schema_version = EVO_PROJECT_RECIPE_SCHEMA_VERSION,
        .search_schema_version = EVO_PROJECT_SEARCH_SCHEMA_VERSION,
        .mutation_policy_version = EVO_PROJECT_SEARCH_MUTATION_POLICY_VERSION,
        .crossover_policy_version = EVO_PROJECT_SEARCH_CROSSOVER_POLICY_VERSION,
        .repair_policy_version = EVO_PROJECT_SEARCH_REPAIR_POLICY_VERSION,
        .search_policy_identity = EVO_PRODUCT_SEARCH_POLICY_ID,
        .evaluation_provider_identity = EVO_PROJECT_PROVIDER_LOCAL_EVALUATION_ID,
        .orchestration_policy_identity = EVO_PRODUCT_ORCHESTRATION_POLICY_ID,
        .toolchain_identity = engine->toolchain,
        .workload_identity = engine->workload_identity,
        .artifact_schema_identity = EVO_PRODUCT_JOURNAL_SCHEMA,
        .random_seed = engine->session->manifest.search.seed,
        /* The journal itself is the only state: resuming re-runs the seeded
         * search and reuses each recorded outcome. */
        .committed_generation = 0U,
        .committed_lineage_fingerprint = "evaluation-journal",
    };
}

int evo_product_checkpoint_save(evo_product_engine_t *engine)
{
    const evo_project_orchestration_checkpoint_identity_t identity = evo_product_checkpoint_identity(engine);
    evo_project_orchestration_checkpoint_t checkpoint = {0};
    evo_candidate_buffer_t journal = {0};
    char partial[64];
    int directory;
    bool success;

    if (engine->checkpoint == NULL) {
        return EVO_PROJECT_COMMAND_EXIT_SUCCESS;
    }
    directory = engine->checkpoint->parent_fd;
    success = evo_product_journal_format(engine, &journal) &&
              evo_project_format(partial, sizeof(partial), ".evo-checkpoint-%ld", (long)getpid()) > 0 &&
              evo_project_orchestration_checkpoint_create(&identity, journal.bytes, journal.size, &evo_product_checkpoint_limits,
                                                          &checkpoint) == EVO_PROJECT_ORCHESTRATION_CHECKPOINT_SUCCESS;
    if (success) {
        success = evo_product_write(directory, partial, (const char *)checkpoint.serialized, checkpoint.serialized_size) &&
                  renameat(directory, partial, directory, engine->checkpoint->output_name) == 0 && fsync(directory) == 0;
        if (!success) {
            (void)unlinkat(directory, partial, 0);
        }
    }
    evo_project_orchestration_checkpoint_destroy(&checkpoint);
    evo_candidate_buffer_close(&journal);
    if (!success) {
        (void)fprintf(stderr, "evo: checkpoint: could not be written\n");
        return EVO_PROJECT_COMMAND_EXIT_INTERNAL;
    }
    return EVO_PROJECT_COMMAND_EXIT_SUCCESS;
}

int evo_product_checkpoint_load(const evo_product_engine_t *engine, const evo_product_stage_t *checkpoint_path,
                                char **journal, size_t *journal_size)
{
    const evo_project_orchestration_checkpoint_identity_t identity = evo_product_checkpoint_identity(engine);
    evo_project_orchestration_checkpoint_t checkpoint = {0};
    char *bytes = NULL;
    size_t size = 0U;
    const int descriptor = evo_product_open_relative(checkpoint_path->parent_fd, checkpoint_path->output_name, false);
    bool success = descriptor >= 0 && evo_product_read(descriptor, evo_product_checkpoint_limits.max_checkpoint_bytes, &bytes, &size);
    evo_project_orchestration_checkpoint_status_t status = EVO_PROJECT_ORCHESTRATION_CHECKPOINT_ERROR_FORMAT;

    if (descriptor >= 0) {
        (void)close(descriptor);
    }
    if (success) {
        status = evo_project_orchestration_checkpoint_validate(&identity, bytes, size, &evo_product_checkpoint_limits, &checkpoint);
        success = status == EVO_PROJECT_ORCHESTRATION_CHECKPOINT_SUCCESS;
    }
    if (success) {
        *journal = evo_project_allocate_zeroed(checkpoint.core_checkpoint_size + 1U, sizeof(**journal));
        success = *journal != NULL;
        for (size_t index = 0U; success && index < checkpoint.core_checkpoint_size; index += 1U) {
            (*journal)[index] = (char)checkpoint.core_checkpoint[index];
        }
        *journal_size = checkpoint.core_checkpoint_size;
    } else {
        (void)fprintf(stderr, "evo: checkpoint: %s\n", evo_project_orchestration_checkpoint_status_name(status));
    }
    evo_project_orchestration_checkpoint_destroy(&checkpoint);
    evo_project_release(bytes);
    return success ? EVO_PROJECT_COMMAND_EXIT_SUCCESS : EVO_PROJECT_COMMAND_EXIT_CONFIGURATION;
}

/* ---- one candidate trial ---- */

static int evo_product_trial_apply(evo_product_engine_t *engine, const evo_project_recipe_t *recipe, evo_product_trial_t *trial)
{
    const evo_product_session_t *session = engine->session;
    const evo_project_manifest_budget_t *budget = &session->manifest.budget;
    evo_project_clang_ast_context_t context = {
        .compilation_unit_count = session->baseline.compilation_unit_count,
        .compilation_units = session->baseline.compilation_units,
        .timeout_ms = budget->command_timeout_ms,
        .max_memory_bytes = budget->max_memory_bytes,
        .max_processes = budget->max_processes,
        .max_storage_bytes = budget->max_storage_bytes,
        .max_output_bytes = EVO_PRODUCT_AST_OUTPUT_BYTES,
    };
    int status = EVO_PROJECT_COMMAND_EXIT_SUCCESS;

    trial->applications = evo_project_allocate_zeroed(recipe->record_count, sizeof(*trial->applications));
    if (trial->applications == NULL) {
        return EVO_PROJECT_COMMAND_EXIT_RESOURCE;
    }
    for (size_t index = 0U; index < recipe->record_count; index += 1U) {
        const evo_project_transformation_apply_config_t config = {
            .baseline = &session->baseline,
            .analysis = &session->analysis,
            .recipe = recipe,
            .registry = &engine->registry,
            .record_identity = recipe->records[index].identity,
            .provider_identity = EVO_PROJECT_PROVIDER_CLANG_AST_ID,
            .provider_version = EVO_PROJECT_COMMAND_PROVIDER_IMPLEMENTATION_VERSION,
            .clang_identity = session->compiler_version,
            .limits = evo_product_transformation_limits(),
            .provider = evo_project_clang_ast_provider,
            .provider_context = &context,
        };
        const evo_project_transformation_status_t applied =
            evo_project_transformation_apply(&config, &trial->applications[index]);

        if (applied == EVO_PROJECT_TRANSFORMATION_SUCCESS) {
            trial->application_count += 1U;
            continue;
        }
        if (*session->interrupted != 0) {
            status = EVO_PROJECT_COMMAND_EXIT_INTERRUPTED;
        } else if (applied == EVO_PROJECT_TRANSFORMATION_ERROR_OUT_OF_MEMORY) {
            status = EVO_PROJECT_COMMAND_EXIT_RESOURCE;
        } else {
            evo_product_reason(trial, "transformation", evo_project_transformation_status_name(applied));
        }
        break;
    }
    evo_project_clang_ast_context_destroy(&context);
    return status;
}

static int evo_product_trial_materialize(evo_product_engine_t *engine, const evo_project_recipe_t *recipe,
                                         const char *output, evo_product_trial_t *trial)
{
    const evo_project_candidate_config_t config = {
        .baseline = &engine->session->baseline,
        .recipe = recipe,
        .application_count = trial->application_count,
        .applications = trial->applications,
        .output_path = output,
        .workspace_policy = EVO_PROJECT_CANDIDATE_WORKSPACE_RETAIN,
        .limits = {
            .max_string_bytes = 8192U,
            .max_path_bytes = EVO_PRODUCT_PATH_BYTES - 1U,
            .max_files = 65536U,
            .max_file_bytes = 16777216U,
            .max_total_file_bytes = 134217728U,
            .max_edits = EVO_PRODUCT_MAX_RECORDS,
            .max_patch_bytes = 4194304U,
            .max_evidence_bytes = 4194304U,
        },
    };
    const evo_project_candidate_status_t status = evo_project_candidate_materialize(&config, &trial->candidate);

    if (status == EVO_PROJECT_CANDIDATE_SUCCESS) {
        if (trial->candidate.changed_file_count == 0U || trial->candidate.patch_size == 0U) {
            evo_product_reason(trial, "candidate", "no-source-change");
        }
        return EVO_PROJECT_COMMAND_EXIT_SUCCESS;
    }
    if (status == EVO_PROJECT_CANDIDATE_ERROR_OUT_OF_MEMORY) {
        return EVO_PROJECT_COMMAND_EXIT_RESOURCE;
    }
    if (status == EVO_PROJECT_CANDIDATE_ERROR_CONFLICT || status == EVO_PROJECT_CANDIDATE_ERROR_RESOURCE_LIMIT) {
        evo_product_reason(trial, "candidate", evo_project_candidate_status_name(status));
        return EVO_PROJECT_COMMAND_EXIT_SUCCESS;
    }
    (void)fprintf(stderr, "evo: candidate: %s\n", evo_project_candidate_status_name(status));
    return EVO_PROJECT_COMMAND_EXIT_MATERIALIZATION;
}

/* Prefix argv with /usr/bin/env: gates need an absolute program, and the
 * recorded policy must not contain a run's private paths. */
static char **evo_product_gate_arguments(size_t count, char *const *arguments)
{
    char **gate = evo_project_allocate_zeroed(count + 2U, sizeof(*gate));

    if (gate != NULL) {
        gate[0] = (char *)"/usr/bin/env";
        for (size_t index = 0U; index < count; index += 1U) {
            gate[index + 1U] = arguments[index];
        }
    }
    return gate;
}

static bool evo_product_unit_changed(const evo_project_candidate_t *candidate, const char *file)
{
    for (size_t index = 0U; index < candidate->changed_file_count; index += 1U) {
        if (strcmp(candidate->changed_files[index].path, file) == 0) {
            return true;
        }
    }
    return false;
}

static const char *evo_product_failed_gate(const evo_project_assurance_t *assurance)
{
    for (size_t index = 0U; index < assurance->gate_count; index += 1U) {
        if (assurance->gates[index].disposition != EVO_PROJECT_ASSURANCE_GATE_PASSED &&
            assurance->gates[index].disposition != EVO_PROJECT_ASSURANCE_GATE_NOT_RUN) {
            return assurance->gates[index].gate_id;
        }
    }
    return "incomplete";
}

static int evo_product_trial_assure(evo_product_engine_t *engine, bool finalist, const char *output,
                                    evo_product_trial_t *trial)
{
    static const char *const profiles[] = {EVO_PRODUCT_DECLARED_PROFILE, EVO_PRODUCT_FRONTEND_PROFILE};
    evo_product_session_t *session = engine->session;
    const evo_project_manifest_budget_t *budget = &session->manifest.budget;
    const size_t capacity = 3U + session->baseline.compilation_unit_count;
    evo_project_assurance_gate_t *gates = evo_project_allocate_zeroed(capacity, sizeof(*gates));
    evo_product_name_t *names = evo_project_allocate_zeroed(capacity, sizeof(*names));
    evo_project_sandbox_assurance_context_t runner = {
        .toolchain_identity = engine->toolchain,
        .max_diagnostic_bytes = 4096U,
        .cancel_requested = session->interrupted,
    };
    evo_project_assurance_status_t status = EVO_PROJECT_ASSURANCE_ERROR_OUT_OF_MEMORY;
    size_t count = 0U;
    bool ready = gates != NULL && names != NULL;

    for (size_t index = 0U; ready && index < capacity; index += 1U) {
        const bool declared = index < 3U;
        const evo_project_manifest_command_t *command = declared ? &session->manifest.commands[index] : NULL;
        const evo_project_compilation_record_t *unit = declared ? NULL : &session->baseline.compilation_units[index - 3U];
        size_t argument_count = 0U;
        char **arguments = NULL;

        if (command != NULL && command->argument_count == 0U) {
            continue;
        }
        if (unit != NULL && (!finalist || !evo_product_unit_changed(&trial->candidate, unit->file))) {
            continue;
        }
        if (command != NULL) {
            argument_count = command->argument_count;
            arguments = evo_product_gate_arguments(argument_count, command->arguments);
        } else {
            char **frontend = evo_project_clang_frontend_arguments(unit, &argument_count);

            arguments = frontend == NULL ? NULL : evo_product_gate_arguments(argument_count, frontend);
            evo_project_release(frontend);
        }
        ready = arguments != NULL;
        if (!ready) {
            break;
        }
        (void)evo_project_format(names[count], sizeof(names[count]), declared ? "%s" : "%s-%zu",
                                 command != NULL ? command->stage_id : EVO_PRODUCT_FRONTEND_PROFILE, index - (declared ? index : 3U));
        gates[count] = (evo_project_assurance_gate_t){
            .gate_id = names[count],
            .profile_id = declared ? EVO_PRODUCT_DECLARED_PROFILE : EVO_PRODUCT_FRONTEND_PROFILE,
            .stage = declared ? EVO_PROJECT_ASSURANCE_STAGE_FAST : EVO_PROJECT_ASSURANCE_STAGE_FINALIST,
            .required = true,
            .argument_count = argument_count + 1U,
            .arguments = (const char *const *)arguments,
            .environment_count = session->manifest.environment_count,
            .environment = (const char *const *)session->environment,
            .working_directory = ".",
            .timeout_ms = budget->command_timeout_ms,
            .max_memory_bytes = budget->max_memory_bytes,
            .max_processes = budget->max_processes,
            .max_storage_bytes = budget->max_storage_bytes,
            .max_output_bytes = budget->max_command_output_bytes,
            .network_access = false,
        };
        count += 1U;
    }
    if (ready) {
        const evo_project_assurance_config_t config = {
            .candidate = &trial->candidate,
            .policy_id = EVO_PRODUCT_ASSURANCE_POLICY_ID,
            .execution_provider_identity = EVO_PROJECT_PROVIDER_LINUX_BWRAP_ID,
            .stage = finalist ? EVO_PROJECT_ASSURANCE_STAGE_FINALIST : EVO_PROJECT_ASSURANCE_STAGE_FAST,
            .required_profile_count = finalist ? 2U : 1U,
            .required_profiles = profiles,
            .gate_count = count,
            .gates = gates,
            .output_path = output,
            .limits = {
                .max_string_bytes = 65536U,
                .max_path_bytes = EVO_PRODUCT_PATH_BYTES - 1U,
                .max_gates = capacity,
                .max_arguments = 2048U,
                .max_environment_entries = 128U,
                .max_command_bytes = 1048576U,
                .max_output_bytes = budget->max_command_output_bytes,
                .max_diagnostic_bytes = 4096U,
                .max_evidence_bytes = EVO_PRODUCT_EVIDENCE_BYTES,
                .max_timeout_ms = budget->command_timeout_ms,
                .max_memory_bytes = budget->max_memory_bytes,
                .max_processes = budget->max_processes,
                .max_storage_bytes = budget->max_storage_bytes,
            },
            .runner = evo_project_sandbox_assurance_runner,
            .runner_context = &runner,
        };
        status = evo_project_candidate_assure(&config, &trial->assurance);
    }
    evo_project_sandbox_assurance_context_destroy(&runner);
    for (size_t index = 0U; gates != NULL && index < count; index += 1U) {
        evo_project_release((void *)(uintptr_t)gates[index].arguments);
    }
    evo_project_release(names);
    evo_project_release(gates);
    if (status != EVO_PROJECT_ASSURANCE_SUCCESS) {
        (void)fprintf(stderr, "evo: assurance: %s\n", evo_project_assurance_status_name(status));
        return status == EVO_PROJECT_ASSURANCE_ERROR_OUT_OF_MEMORY
                   ? EVO_PROJECT_COMMAND_EXIT_RESOURCE
                   : evo_product_sandbox_failure(engine, runner.last_status, EVO_PROJECT_COMMAND_EXIT_CANDIDATE);
    }
    if (finalist ? !trial->assurance.champion_eligible : !trial->assurance.performance_eligible) {
        evo_product_reason(trial, "assurance", evo_product_failed_gate(&trial->assurance));
    }
    return EVO_PROJECT_COMMAND_EXIT_SUCCESS;
}

static int evo_product_trial_measure(evo_product_engine_t *engine, bool finalist, const char *output,
                                     evo_product_trial_t *trial)
{
    evo_product_session_t *session = engine->session;
    const evo_project_manifest_t *manifest = &session->manifest;
    const evo_project_manifest_command_t *benchmark = &manifest->commands[EVO_PROJECT_COMMAND_BENCHMARK - 1];
    const char *const *arguments = (const char *const *)benchmark->arguments;
    const evo_project_measurement_command_t command = {
        .workload_id = engine->workload,
        .baseline_workspace_path = engine->baseline_workspace,
        .candidate_workspace_path = trial->candidate.workspace_path,
        .working_directory = ".",
        .baseline_argument_count = benchmark->argument_count,
        .baseline_arguments = arguments,
        .candidate_argument_count = benchmark->argument_count,
        .candidate_arguments = arguments,
        .environment_count = manifest->environment_count,
        .environment = (const char *const *)session->environment,
        .baseline_binary_path = engine->binary_path,
        .candidate_binary_path = engine->binary_path,
        .max_memory_bytes = manifest->budget.max_memory_bytes,
        .max_processes = manifest->budget.max_processes,
        .max_storage_bytes = manifest->budget.max_storage_bytes,
        .max_output_bytes = manifest->budget.max_command_output_bytes,
        .network_access = false,
        .reliability_ppm = EVO_PROJECT_MEASUREMENT_PPM_SCALE,
        .maintainability_ppm = EVO_PROJECT_MEASUREMENT_PPM_SCALE,
    };
    evo_project_sandbox_measurement_context_t provider = {
        .workload_count = 1U,
        .workloads = &command,
        .cancel_requested = session->interrupted,
    };
    const evo_project_measurement_workload_policy_t policy = {
        .workload_id = engine->workload,
        .warmup_count = 1U,
        .repetition_count = finalist ? EVO_PRODUCT_CONFIRMATION_PAIRS : 3U,
        .minimum_included_repetitions = finalist ? EVO_PRODUCT_CONFIRMATION_PAIRS : 3U,
        .order = EVO_PROJECT_MEASUREMENT_ALTERNATE_BASELINE_FIRST,
        .outlier_policy = EVO_PROJECT_MEASUREMENT_OUTLIER_NONE,
        /* No sample is discarded, and there is no range cutoff: one interrupted
         * run would void the whole measurement. Medians and the confirmation
         * run's paired sign test handle noise. */
        .max_runtime_range_ppm = UINT32_MAX,
        .comparison_tolerance_ppm = 10000U,
        .minimum_improvement_ppm = 20000U,
        .timeout_ms = manifest->budget.command_timeout_ms,
        .workload_weight = 1.0,
        .peak_memory_mix_weight = 0.0,
        .binary_size_mix_weight = 1.0,
    };
    evo_project_measurement_status_t status;

    if (!evo_product_binary_digest(trial->candidate.workspace_path, engine->binary_path, trial->candidate_binary)) {
        evo_product_reason(trial, "measurement", "program-missing");
        return EVO_PROJECT_COMMAND_EXIT_SUCCESS;
    }
    const evo_project_measurement_config_t config = {
        .assurance = &trial->assurance,
        .baseline_identity = session->baseline.baseline_fingerprint,
        .policy_id = finalist ? EVO_PRODUCT_CONFIRMATION_POLICY_ID : EVO_PRODUCT_SCREENING_POLICY_ID,
        .measurement_provider_identity = EVO_PROJECT_PROVIDER_LINUX_BWRAP_ID,
        .condition = {
            .hardware_identity = engine->hardware,
            .operating_system_identity = engine->operating_system,
            .compiler_identity = engine->toolchain,
            .linker_identity = engine->toolchain,
            .optimization_flags_identity = session->baseline.normalized_build_fingerprint,
            .environment_identity = session->baseline.manifest_fingerprint,
            .dataset_identity = engine->workload,
            .baseline_binary_identity = engine->baseline_binary,
            .candidate_binary_identity = trial->candidate_binary,
        },
        .workload_count = 1U,
        .workloads = &policy,
        .fitness_weights = {
            .correctness = 1.0,
            .performance = 1.0,
            .memory_use = 0.01,
            .reliability = 0.0,
            .maintainability = 0.0,
            .constraint_penalty = 1.0,
        },
        .output_path = output,
        .limits = {
            .max_string_bytes = 65536U,
            .max_workloads = 1U,
            .max_samples = 64U,
            .max_evidence_bytes = 4194304U,
            .max_timeout_ms = manifest->budget.command_timeout_ms,
        },
        .provider = evo_project_sandbox_measurement_provider,
        .provider_context = &provider,
    };
    status = evo_project_candidate_measure(&config, &trial->measurement);
    if (status != EVO_PROJECT_MEASUREMENT_SUCCESS) {
        (void)fprintf(stderr, "evo: measurement: %s\n", evo_project_measurement_status_name(status));
        return status == EVO_PROJECT_MEASUREMENT_ERROR_OUT_OF_MEMORY
                   ? EVO_PROJECT_COMMAND_EXIT_RESOURCE
                   : evo_product_sandbox_failure(engine, provider.last_status, EVO_PROJECT_COMMAND_EXIT_CANDIDATE);
    }
    evo_product_sign_test(&trial->measurement, &trial->sign_test);
    if (!trial->measurement.fitness_available) {
        evo_product_reason(trial, "measurement", evo_project_measurement_comparison_name(trial->measurement.overall_comparison));
    } else if (finalist && trial->measurement.overall_comparison != EVO_PROJECT_MEASUREMENT_FASTER) {
        evo_product_reason(trial, "confirmation", evo_project_measurement_comparison_name(trial->measurement.overall_comparison));
    }
    return EVO_PROJECT_COMMAND_EXIT_SUCCESS;
}

int evo_product_trial_run(evo_product_engine_t *engine, const evo_project_recipe_t *recipe,
                          bool finalist, const char *directory, evo_product_trial_t *trial)
{
    char output[EVO_PRODUCT_PATH_BYTES];
    char assurance[EVO_PRODUCT_PATH_BYTES];
    char measurement[EVO_PRODUCT_PATH_BYTES];
    const int o = evo_project_format(output, sizeof(output), "%s/%s", engine->session->stage->stage_path, directory);
    const int a = evo_project_format(assurance, sizeof(assurance), "%s/assurance", output);
    const int m = evo_project_format(measurement, sizeof(measurement), "%s/measurement", output);
    int status;

    if (o <= 0 || (size_t)o >= sizeof(output) || a <= 0 || (size_t)a >= sizeof(assurance) ||
        m <= 0 || (size_t)m >= sizeof(measurement)) {
        return EVO_PROJECT_COMMAND_EXIT_RESOURCE;
    }
    status = evo_product_trial_apply(engine, recipe, trial);
    if (status == EVO_PROJECT_COMMAND_EXIT_SUCCESS && trial->reason[0] == '\0') {
        status = evo_product_trial_materialize(engine, recipe, output, trial);
    }
    if (status == EVO_PROJECT_COMMAND_EXIT_SUCCESS && trial->reason[0] == '\0') {
        status = evo_product_trial_assure(engine, finalist, assurance, trial);
    }
    if (status == EVO_PROJECT_COMMAND_EXIT_SUCCESS && trial->reason[0] == '\0') {
        status = evo_product_trial_measure(engine, finalist, measurement, trial);
    }
    if (*engine->session->interrupted != 0 && status != EVO_PROJECT_COMMAND_EXIT_INTERNAL) {
        status = EVO_PROJECT_COMMAND_EXIT_INTERRUPTED;
    }
    return status;
}

void evo_product_trial_destroy(evo_product_trial_t *trial)
{
    evo_project_measurement_destroy(&trial->measurement);
    evo_project_assurance_destroy(&trial->assurance);
    evo_project_candidate_destroy(&trial->candidate);
    for (size_t index = 0U; index < trial->application_count; index += 1U) {
        evo_project_transformation_application_destroy(&trial->applications[index]);
    }
    evo_project_release(trial->applications);
    *trial = (evo_product_trial_t){0};
}

void evo_product_sign_test(const evo_project_measurement_t *measurement, evo_product_sign_test_t *result)
{
    uint64_t combinations = 1U;

    *result = (evo_product_sign_test_t){0};
    for (size_t left = 0U; left < measurement->sample_count; left += 1U) {
        const evo_project_measurement_sample_t *baseline = &measurement->samples[left];

        if (baseline->subject != EVO_PROJECT_MEASUREMENT_BASELINE || baseline->phase != EVO_PROJECT_MEASUREMENT_RECORDED) {
            continue;
        }
        result->pairs += 1U;
        for (size_t right = 0U; right < measurement->sample_count; right += 1U) {
            const evo_project_measurement_sample_t *candidate = &measurement->samples[right];

            if (candidate->subject == EVO_PROJECT_MEASUREMENT_CANDIDATE && candidate->phase == EVO_PROJECT_MEASUREMENT_RECORDED &&
                candidate->pair_index == baseline->pair_index) {
                /* A tie or an incomplete sample counts against the candidate. */
                result->wins += baseline->completed && candidate->completed && candidate->runtime_ns < baseline->runtime_ns ? 1U : 0U;
                break;
            }
        }
    }
    if (result->pairs > 32U) {
        result->tail = UINT64_MAX;
        return;
    }
    for (uint64_t count = 0U; count <= result->pairs; count += 1U) {
        if (count >= result->wins) {
            result->tail += combinations;
        }
        combinations = combinations * (result->pairs - count) / (count + 1U);
    }
}

bool evo_product_sign_test_passes(const evo_product_sign_test_t *test, uint64_t risk)
{
    return test->pairs > 0U && test->pairs <= 32U && risk > 0U &&
           test->tail <= (UINT64_C(1) << test->pairs) / risk;
}

/* ---- search ---- */

static void evo_product_outcome(const evo_product_evaluation_t *entry, evo_project_search_evaluation_outcome_t *outcome)
{
    *outcome = (evo_project_search_evaluation_outcome_t){
        .schema_version = EVO_PROJECT_SEARCH_SCHEMA_VERSION,
        .accepted = entry->measured,
        .correctness_preserved = entry->measured,
        .performance_eligible = entry->measured,
        .fitness_available = entry->measured,
        .candidate_fingerprint = entry->measured ? entry->candidate : NULL,
        .assurance_fingerprint = entry->measured ? entry->assurance : NULL,
        .measurement_fingerprint = entry->measured ? entry->measurement : NULL,
        .fitness = entry->fitness,
    };
}

static bool evo_product_retain_genome(evo_product_evaluation_t *entry, const evo_project_recipe_t *recipe)
{
    if (entry->genome != NULL) {
        return true;
    }
    entry->genome = evo_project_allocate_zeroed(recipe->genome_size, 1U);
    if (entry->genome == NULL) {
        return false;
    }
    for (size_t index = 0U; index < recipe->genome_size; index += 1U) {
        entry->genome[index] = recipe->genome[index];
    }
    entry->genome_size = recipe->genome_size;
    return true;
}

static evo_project_search_status_t evo_product_evaluate(const evo_project_search_evaluation_request_t *request, void *opaque,
                                                        evo_project_search_evaluation_outcome_t *outcome)
{
    evo_product_engine_t *engine = opaque;
    const evo_project_recipe_t *recipe = request->recipe;
    evo_product_evaluation_t *entry = NULL;
    evo_product_trial_t trial = {0};

    if (engine->failure != EVO_PROJECT_COMMAND_EXIT_SUCCESS) {
        return EVO_PROJECT_SEARCH_ERROR_PROVIDER;
    }
    for (size_t index = 0U; index < engine->journal_count; index += 1U) {
        if (strcmp(engine->journal[index].recipe, recipe->recipe_fingerprint) == 0) {
            entry = &engine->journal[index];
            break;
        }
    }
    if (entry == NULL && engine->journal_only) {
        (void)fprintf(stderr, "evo: replay: the search reached a recipe that the journal does not record\n");
        engine->failure = EVO_PROJECT_COMMAND_EXIT_REPLAY_MISMATCH;
        return EVO_PROJECT_SEARCH_ERROR_PROVIDER;
    }
    if (entry == NULL) {
        engine->failure = evo_product_trial_run(engine, recipe, false, "work/evaluation", &trial);
        entry = engine->failure == EVO_PROJECT_COMMAND_EXIT_SUCCESS ? evo_product_journal_append(engine) : NULL;
        if (entry == NULL) {
            engine->failure = engine->failure == EVO_PROJECT_COMMAND_EXIT_SUCCESS ? EVO_PROJECT_COMMAND_EXIT_RESOURCE : engine->failure;
        } else {
            entry->measured = trial.reason[0] == '\0';
            entry->fitness = entry->measured ? trial.measurement.fitness : (evo_fitness_t){0};
            if (!evo_product_copy(entry->recipe, sizeof(entry->recipe), recipe->recipe_fingerprint) ||
                !evo_product_copy(entry->candidate, sizeof(entry->candidate), trial.candidate.candidate_fingerprint) ||
                !evo_product_copy(entry->assurance, sizeof(entry->assurance), trial.assurance.assurance_fingerprint) ||
                !evo_product_copy(entry->measurement, sizeof(entry->measurement), trial.measurement.measurement_fingerprint) ||
                !evo_product_copy(entry->reason, sizeof(entry->reason), trial.reason)) {
                engine->failure = EVO_PROJECT_COMMAND_EXIT_INTERNAL;
            } else {
                engine->fresh_evaluations += 1U;
                engine->failure = evo_product_checkpoint_save(engine);
            }
        }
        evo_product_trial_destroy(&trial);
        if (!evo_product_remove_tree(engine->session->stage->directory_fd, "work/evaluation")) {
            engine->failure = EVO_PROJECT_COMMAND_EXIT_INTERNAL;
        }
        if (engine->failure != EVO_PROJECT_COMMAND_EXIT_SUCCESS) {
            return EVO_PROJECT_SEARCH_ERROR_PROVIDER;
        }
    }
    if (!evo_product_retain_genome(entry, recipe)) {
        engine->failure = EVO_PROJECT_COMMAND_EXIT_RESOURCE;
        return EVO_PROJECT_SEARCH_ERROR_OUT_OF_MEMORY;
    }
    evo_product_outcome(entry, outcome);
    return EVO_PROJECT_SEARCH_SUCCESS;
}

int evo_product_search(evo_product_engine_t *engine, evo_project_search_t *search)
{
    const evo_project_manifest_t *manifest = &engine->session->manifest;
    const evo_project_manifest_search_t *declared = &manifest->search;
    const evo_project_manifest_budget_t *budget = &manifest->budget;
    evo_project_search_orchestration_trace_t trace = {0};
    evo_project_local_evaluation_slot_t *slots;
    size_t lineage;

    if (engine->session->analysis.opportunity_count == 0U) {
        (void)fprintf(stderr, "evo: search: the analysis found no opportunity\n");
        return EVO_PROJECT_COMMAND_EXIT_NO_ELIGIBLE_CHAMPION;
    }
    if (declared->population > EVO_PRODUCT_MAX_EVALUATIONS || declared->generations >= EVO_PRODUCT_MAX_EVALUATIONS ||
        declared->population * (declared->generations + 1U) > EVO_PRODUCT_MAX_EVALUATIONS) {
        (void)fprintf(stderr, "evo: search: population and generations exceed %u evaluations\n", EVO_PRODUCT_MAX_EVALUATIONS);
        return EVO_PROJECT_COMMAND_EXIT_RESOURCE;
    }
    lineage = declared->population * (declared->generations + 1U);
    slots = evo_project_allocate_zeroed(declared->population, sizeof(*slots));
    if (slots == NULL) {
        return EVO_PROJECT_COMMAND_EXIT_RESOURCE;
    }
    evo_project_local_evaluation_context_t evaluation = {
        .evaluator = evo_product_evaluate,
        .evaluator_context = engine,
        .capabilities = {
            .schema_version = EVO_PROJECT_ORCHESTRATION_SCHEMA_VERSION,
            .cpu_limit_enforced = true,
            .address_space_limit_enforced = true,
            .process_limit_enforced = true,
            .storage_limit_enforced = true,
            .output_limit_enforced = true,
            .timeout_enforced = true,
            .filesystem_isolation_enforced = true,
            .network_isolation_enforced = true,
            .descendant_cleanup_enforced = true,
        },
        .slot_count = declared->population,
        .slots = slots,
    };
    const evo_project_search_config_t config = {
        .recipe_context = engine->recipe_context,
        .genome_size = EVO_PRODUCT_GENOME_BYTES,
        .population_size = declared->population,
        .generation_limit = declared->generations,
        .tournament_size = declared->population < 2U ? 1U : 2U,
        .crossover_rate = 0.5,
        .mutation_rate = 0.75,
        .random_seed = declared->seed,
        .max_core_population_bytes = EVO_PRODUCT_CORE_BYTES,
        .max_core_evaluation_bytes = EVO_PRODUCT_CORE_BYTES,
        .max_core_child_population_bytes = EVO_PRODUCT_CORE_BYTES,
        .max_core_diversity_work = SIZE_MAX,
        .policy = {
            .schema_version = EVO_PROJECT_SEARCH_SCHEMA_VERSION,
            .identity = EVO_PRODUCT_SEARCH_POLICY_ID,
            .mutation_policy_version = EVO_PROJECT_SEARCH_MUTATION_POLICY_VERSION,
            .crossover_policy_version = EVO_PROJECT_SEARCH_CROSSOVER_POLICY_VERSION,
            .repair_policy_version = EVO_PROJECT_SEARCH_REPAIR_POLICY_VERSION,
            .initial_record_count = 1U,
            .maximum_record_count = EVO_PRODUCT_MAX_RECORDS,
            .mutation_operation_mask = EVO_PROJECT_SEARCH_MUTATION_ALL,
            .max_mutations_per_event = 2U,
            .max_repair_passes = 8U,
        },
        .evaluation_provider_identity = EVO_PROJECT_PROVIDER_LOCAL_EVALUATION_ID,
        .evaluation_provider = evo_product_evaluate,
        .evaluation_provider_context = engine,
        .limits = {
            .max_string_bytes = 8192U,
            .max_records = EVO_PRODUCT_MAX_RECORDS,
            .max_parameters_per_record = 64U,
            .max_mutations_per_event = 2U,
            .max_repair_passes = 8U,
            .max_lineage_records = lineage,
            .max_operator_events = lineage * 8U,
            .max_evidence_bytes = EVO_PRODUCT_EVIDENCE_BYTES,
            .max_total_bytes = 268435456U,
        },
    };
    evo_project_search_orchestration_policy_t policy = {
        .schema_version = EVO_PROJECT_ORCHESTRATION_SCHEMA_VERSION,
        .identity = EVO_PRODUCT_ORCHESTRATION_POLICY_ID,
        .resources = {
            .schema_version = EVO_PROJECT_ORCHESTRATION_SCHEMA_VERSION,
            /* Timing evidence would be disturbed by concurrent candidates, so
             * execution is serial; workers only bound the dispatch wave. */
            .external_worker_count = declared->workers,
            .cpu_time_ms = budget->command_timeout_ms,
            .address_space_bytes = budget->max_memory_bytes,
            .descendant_process_count = budget->max_processes,
            .storage_bytes = budget->max_storage_bytes,
            .output_bytes = (uint64_t)budget->max_command_output_bytes,
            .wall_timeout_ms = budget->command_timeout_ms,
            .workspace_bytes = budget->max_storage_bytes,
            .require_filesystem_isolation = true,
            .require_network_isolation = true,
            .require_descendant_cleanup = true,
        },
        .limits = {
            .max_string_bytes = 8192U,
            .max_candidates = declared->population,
            .max_external_workers = declared->workers,
            .max_poll_rounds = 1024U + (declared->population * 8U),
            .max_cpu_time_ms = budget->command_timeout_ms,
            .max_address_space_bytes = budget->max_memory_bytes,
            .max_descendant_process_count = budget->max_processes,
            .max_storage_bytes = budget->max_storage_bytes,
            .max_output_bytes = (uint64_t)budget->max_command_output_bytes,
            .max_wall_timeout_ms = budget->command_timeout_ms,
            .max_workspace_bytes = budget->max_storage_bytes,
            .max_total_bytes = 67108864U,
        },
    };
    evo_project_search_status_t status = EVO_PROJECT_SEARCH_ERROR_POLICY_INVALID;

    if (evo_project_local_evaluation_provider_init(&evaluation, &policy.provider)) {
        status = evo_project_search_run_orchestrated_with_trace(&config, &policy, search, &trace);
    }
    evo_project_search_orchestration_trace_destroy(&trace);
    evo_project_release(slots);
    if (engine->failure != EVO_PROJECT_COMMAND_EXIT_SUCCESS) {
        return engine->failure;
    }
    if (*engine->session->interrupted != 0) {
        return EVO_PROJECT_COMMAND_EXIT_INTERRUPTED;
    }
    if (status == EVO_PROJECT_SEARCH_SUCCESS) {
        return EVO_PROJECT_COMMAND_EXIT_SUCCESS;
    }
    (void)fprintf(stderr, "evo: search: %s after %zu evaluations\n", evo_project_search_status_name(status), engine->journal_count);
    if (status == EVO_PROJECT_SEARCH_ERROR_NO_VALID_CANDIDATE) {
        return EVO_PROJECT_COMMAND_EXIT_NO_ELIGIBLE_CHAMPION;
    }
    return status == EVO_PROJECT_SEARCH_ERROR_RESOURCE_LIMIT || status == EVO_PROJECT_SEARCH_ERROR_OUT_OF_MEMORY
               ? EVO_PROJECT_COMMAND_EXIT_RESOURCE
               : EVO_PROJECT_COMMAND_EXIT_INTERNAL;
}
