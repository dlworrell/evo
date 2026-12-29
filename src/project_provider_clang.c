#if defined(__APPLE__)
#define _DARWIN_C_SOURCE
#endif
#define _POSIX_C_SOURCE 200809L

#include "internal/project_provider_clang.h"

#include "internal/project_json.h"
#include "internal/project_provider.h"
#include "internal/project_provider_clang_ast_authority.h"
#include "internal/project_provider_sandbox.h"
#include "internal/project_runtime.h"

#include <errno.h>
#include <fcntl.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

static char *evo_clang_duplicate(const char *value)
{
    size_t size;
    char *copy;

    if (value == NULL) {
        return NULL;
    }
    size = strlen(value);
    if (size == SIZE_MAX) {
        return NULL;
    }
    copy = evo_project_allocate_zeroed(size + 1U, sizeof(*copy));
    if (copy == NULL) {
        return NULL;
    }
    {
        size_t index;

        for (index = 0U; index < size; index += 1U) {
            copy[index] = value[index];
        }
    }
    copy[size] = '\0';
    return copy;
}

static char *evo_clang_format_identity(
    size_t maximum_bytes,
    const char *domain,
    const char *translation_unit,
    uint32_t line,
    uint32_t column,
    const char *name)
{
    char *value;
    int written;

    if (maximum_bytes == 0U || maximum_bytes == SIZE_MAX) {
        return NULL;
    }
    value = evo_project_allocate_zeroed(maximum_bytes + 1U, sizeof(*value));
    if (value == NULL) {
        return NULL;
    }
    written = evo_project_format(
        value,
        maximum_bytes + 1U,
        "%s:%s:%u:%u:%s",
        domain,
        translation_unit,
        (unsigned int)line,
        (unsigned int)column,
        name);
    if (written <= 0 || (size_t)written > maximum_bytes) {
        evo_project_release(value);
        return NULL;
    }
    return value;
}

static void evo_clang_release_location(
    evo_project_source_location_record_t *record)
{
    if (record == NULL) {
        return;
    }
    evo_project_release((void *)record->identity);
    evo_project_release((void *)record->file);
    evo_project_release((void *)record->spelling_identity);
    *record = (evo_project_source_location_record_t){0};
}

static void evo_clang_release_declaration(
    evo_project_declaration_record_t *record)
{
    if (record == NULL) {
        return;
    }
    evo_project_release((void *)record->identity);
    evo_project_release((void *)record->name);
    evo_project_release((void *)record->translation_unit);
    *record = (evo_project_declaration_record_t){0};
}

static void evo_clang_release_optimization(
    evo_project_optimization_record_t *record)
{
    evo_project_release((void *)record->identity);
    evo_project_release((void *)record->pass_name);
    evo_project_release((void *)record->function_identity);
    evo_project_release((void *)record->location_identity);
    evo_project_release((void *)record->message);
    *record = (evo_project_optimization_record_t){0};
}

void evo_project_clang_analysis_context_destroy(
    evo_project_clang_analysis_context_t *context)
{
    size_t index;

    if (context == NULL) {
        return;
    }
    for (index = 0U; index < context->source_location_count; index += 1U) {
        evo_clang_release_location(&context->source_locations[index]);
    }
    for (index = 0U; index < context->declaration_count; index += 1U) {
        evo_clang_release_declaration(&context->declarations[index]);
    }
    for (index = 0U; index < context->optimization_record_count; index += 1U) {
        evo_clang_release_optimization(&context->optimization_records[index]);
    }
    evo_project_release(context->source_locations);
    evo_project_release(context->declarations);
    evo_project_release(context->optimization_records);
    *context = (evo_project_clang_analysis_context_t){0};
}

static bool evo_clang_context_prepare(
    const evo_project_analysis_request_t *request,
    evo_project_clang_analysis_context_t *context)
{
    if (request->limits.max_source_locations == 0U ||
        request->limits.max_declarations == 0U ||
        request->limits.max_optimization_records == 0U) {
        return false;
    }
    context->source_locations = evo_project_allocate_zeroed(
        request->limits.max_source_locations,
        sizeof(*context->source_locations));
    context->declarations = evo_project_allocate_zeroed(
        request->limits.max_declarations,
        sizeof(*context->declarations));
    context->optimization_records = evo_project_allocate_zeroed(
        request->limits.max_optimization_records,
        sizeof(*context->optimization_records));
    if (context->source_locations == NULL || context->declarations == NULL ||
        context->optimization_records == NULL) {
        evo_project_clang_analysis_context_destroy(context);
        return false;
    }
    context->source_location_capacity = request->limits.max_source_locations;
    context->declaration_capacity = request->limits.max_declarations;
    context->optimization_record_capacity =
        request->limits.max_optimization_records;
    return true;
}

static bool evo_clang_relative_path_safe(const char *path)
{
    size_t component_start = 0U;
    size_t index;

    if (path == NULL || path[0] == '\0' || path[0] == '/') {
        return false;
    }
    for (index = 0U;; index += 1U) {
        const unsigned char byte = (unsigned char)path[index];

        if (byte == 0U || byte == (unsigned char)'/') {
            const size_t component_size = index - component_start;

            if (component_size == 0U ||
                (component_size == 1U && path[component_start] == '.') ||
                (component_size == 2U && path[component_start] == '.' &&
                 path[component_start + 1U] == '.')) {
                return false;
            }
            if (byte == 0U) {
                return true;
            }
            component_start = index + 1U;
            continue;
        }
        if (byte == (unsigned char)'\\' || byte == (unsigned char)':' ||
            byte < 0x20U || byte == 0x7fU) {
            return false;
        }
    }
}

/* An include directory may also be the project root itself. */
static bool evo_clang_include_path_safe(const char *path)
{
    return path != NULL && (strcmp(path, ".") == 0 || evo_clang_relative_path_safe(path));
}

static bool evo_clang_safe_define(const char *argument)
{
    size_t index;

    if (argument == NULL || argument[0] != '-' ||
        (argument[1] != 'D' && argument[1] != 'U') || argument[2] == '\0') {
        return false;
    }
    for (index = 2U; argument[index] != '\0'; index += 1U) {
        const unsigned char byte = (unsigned char)argument[index];

        if (byte < 0x20U || byte == 0x7fU || byte == (unsigned char)'@') {
            return false;
        }
    }
    return true;
}

static bool evo_clang_safe_standard(const char *argument)
{
    static const char prefix[] = "-std=";
    size_t index;

    if (argument == NULL || strncmp(argument, prefix, sizeof(prefix) - 1U) != 0 ||
        argument[sizeof(prefix) - 1U] == '\0') {
        return false;
    }
    for (index = sizeof(prefix) - 1U; argument[index] != '\0'; index += 1U) {
        const unsigned char byte = (unsigned char)argument[index];

        if (!((byte >= (unsigned char)'A' && byte <= (unsigned char)'Z') ||
              (byte >= (unsigned char)'a' && byte <= (unsigned char)'z') ||
              (byte >= (unsigned char)'0' && byte <= (unsigned char)'9') ||
              byte == (unsigned char)'+' || byte == (unsigned char)'-')) {
            return false;
        }
    }
    return true;
}

static bool evo_clang_ignored_flag(const char *argument)
{
    return strcmp(argument, "-c") == 0 || strcmp(argument, "-g") == 0 ||
           strcmp(argument, "-pipe") == 0 || strcmp(argument, "-pthread") == 0 ||
           strncmp(argument, "-O", 2U) == 0 ||
           strncmp(argument, "-W", 2U) == 0;
}

static bool evo_clang_forbidden_flag(const char *argument)
{
    static const char *const prefixes[] = {
        "@",
        "-Xclang",
        "-load",
        "-fplugin",
        "-plugin",
        "-cc1",
        "--config",
        "-include",
        "-imacros",
        "-B",
        "--sysroot",
        "-isysroot",
        "-isystem",
        "-iquote",
        "-MJ",
        "-MF",
        "-MT",
        "-MQ"};
    size_t index;

    for (index = 0U; index < sizeof(prefixes) / sizeof(prefixes[0]); index += 1U) {
        const size_t length = strlen(prefixes[index]);

        if (strncmp(argument, prefixes[index], length) == 0) {
            return true;
        }
    }
    return false;
}

static bool evo_clang_same_source_operand(
    const char *argument,
    const evo_project_analysis_request_t *request)
{
    size_t index;

    for (index = 0U; index < request->compilation_unit_count; index += 1U) {
        if (strcmp(argument, request->compilation_units[index].file) == 0) {
            return true;
        }
    }
    return false;
}

static char **evo_clang_build_arguments(
    const evo_project_analysis_request_t *request,
    const evo_project_compilation_record_t *unit,
    size_t *argument_count)
{
    size_t capacity;
    size_t position = 0U;
    size_t index;
    char **arguments;

    if (unit->command_form != EVO_PROJECT_COMPILE_COMMAND_ARGUMENTS ||
        unit->argument_count == 0U || unit->arguments == NULL ||
        unit->argument_count > SIZE_MAX - 8U) {
        return NULL;
    }
    capacity = unit->argument_count + 8U;
    arguments = evo_project_allocate_zeroed(capacity, sizeof(*arguments));
    if (arguments == NULL) {
        return NULL;
    }
    arguments[position++] = (char *)"clang";
    arguments[position++] = (char *)"-fsyntax-only";
    arguments[position++] = (char *)"-Xclang";
    arguments[position++] = (char *)"-ast-dump=json";
    for (index = 1U; index < unit->argument_count; index += 1U) {
        const char *argument = unit->arguments[index];

        if (argument == NULL || argument[0] == '\0' ||
            evo_clang_forbidden_flag(argument)) {
            evo_project_release(arguments);
            return NULL;
        }
        if (strcmp(argument, "-o") == 0) {
            if (index + 1U >= unit->argument_count) {
                evo_project_release(arguments);
                return NULL;
            }
            index += 1U;
            continue;
        }
        if (strcmp(argument, "-I") == 0) {
            if (index + 1U >= unit->argument_count ||
                !evo_clang_include_path_safe(unit->arguments[index + 1U])) {
                evo_project_release(arguments);
                return NULL;
            }
            arguments[position++] = (char *)argument;
            arguments[position++] = (char *)unit->arguments[index + 1U];
            index += 1U;
            continue;
        }
        if (strncmp(argument, "-I", 2U) == 0) {
            if (!evo_clang_include_path_safe(argument + 2U)) {
                evo_project_release(arguments);
                return NULL;
            }
            arguments[position++] = (char *)argument;
            continue;
        }
        if (evo_clang_safe_standard(argument) || evo_clang_safe_define(argument)) {
            arguments[position++] = (char *)argument;
            continue;
        }
        if (evo_clang_ignored_flag(argument) ||
            evo_clang_same_source_operand(argument, request)) {
            continue;
        }
        if (argument[0] != '-') {
            continue;
        }
        evo_project_release(arguments);
        return NULL;
    }
    arguments[position++] = (char *)unit->file;
    arguments[position] = NULL;
    *argument_count = position;
    return arguments;
}

static int evo_clang_object_member(
    const char *json,
    const evo_project_json_token_t *tokens,
    size_t token_count,
    size_t object_index,
    const char *name,
    size_t *value_index)
{
    if (object_index >= token_count ||
        tokens[object_index].type != EVO_PROJECT_JSON_OBJECT) {
        return -1;
    }
    return evo_project_json_object_get(
        json, tokens, token_count, object_index, name, value_index);
}

static char *evo_clang_string_member(
    const char *json,
    const evo_project_json_token_t *tokens,
    size_t token_count,
    size_t object_index,
    const char *name,
    size_t maximum_bytes)
{
    size_t value_index;
    char *value = NULL;

    if (evo_clang_object_member(
            json,
            tokens,
            token_count,
            object_index,
            name,
            &value_index) != 1 ||
        tokens[value_index].type != EVO_PROJECT_JSON_STRING ||
        evo_project_json_decode_string(
            json, &tokens[value_index], maximum_bytes, &value) !=
            EVO_PROJECT_JSON_SUCCESS) {
        return NULL;
    }
    return value;
}

typedef struct evo_clang_source {
    unsigned char *bytes;
    size_t size;
} evo_clang_source_t;

static evo_project_analysis_status_t evo_clang_source_open(
    const evo_project_analysis_request_t *request,
    const char *file,
    evo_clang_source_t *source)
{
    evo_project_analysis_status_t status = EVO_PROJECT_ANALYSIS_ERROR_PROVIDER;
    char path[4096];
    struct stat metadata;
    const int written = evo_project_format(
        path, sizeof(path), "%s/%s", request->snapshot_path, file);
    size_t position = 0U;
    int descriptor;

    if (written <= 0 || (size_t)written >= sizeof(path) ||
        !evo_clang_relative_path_safe(file)) {
        return EVO_PROJECT_ANALYSIS_ERROR_RESOURCE_LIMIT;
    }
    descriptor = open(path, O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    if (descriptor < 0) {
        return EVO_PROJECT_ANALYSIS_ERROR_PROVIDER;
    }
    if (fstat(descriptor, &metadata) == 0 && S_ISREG(metadata.st_mode) &&
        metadata.st_size >= 0 &&
        (uintmax_t)metadata.st_size < (uintmax_t)SIZE_MAX) {
        source->size = (size_t)metadata.st_size;
        /* An empty unit is legal input, so the buffer always has one spare byte. */
        source->bytes = evo_project_allocate_zeroed(source->size + 1U, 1U);
        status = source->bytes == NULL ? EVO_PROJECT_ANALYSIS_ERROR_OUT_OF_MEMORY
                                       : EVO_PROJECT_ANALYSIS_SUCCESS;
    }
    while (status == EVO_PROJECT_ANALYSIS_SUCCESS && position < source->size) {
        const ssize_t count =
            read(descriptor, source->bytes + position, source->size - position);

        if (count < 0 && errno == EINTR) {
            continue;
        }
        if (count <= 0) {
            status = EVO_PROJECT_ANALYSIS_ERROR_PROVIDER;
            break;
        }
        position += (size_t)count;
    }
    if (close(descriptor) != 0 && status == EVO_PROJECT_ANALYSIS_SUCCESS) {
        status = EVO_PROJECT_ANALYSIS_ERROR_PROVIDER;
    }
    if (status != EVO_PROJECT_ANALYSIS_SUCCESS) {
        evo_project_release(source->bytes);
        *source = (evo_clang_source_t){0};
    }
    return status;
}

static bool evo_clang_position(
    const evo_clang_source_t *source,
    size_t offset,
    uint32_t *line,
    uint32_t *column)
{
    size_t index;

    *line = 1U;
    *column = 1U;
    if (offset > source->size) {
        return false;
    }
    for (index = 0U; index < offset; index += 1U) {
        if (*line == UINT32_MAX || *column == UINT32_MAX) {
            return false;
        }
        if (source->bytes[index] == (unsigned char)'\n') {
            *line += 1U;
            *column = 1U;
        } else {
            *column += 1U;
        }
    }
    return true;
}

/*
 * Clang omits "file" and "line" when they repeat the previous location, so
 * their absence says nothing. "includedFrom" marks every header location, and
 * "offset" is always present for a location spelled in the main file.
 */
static bool evo_clang_function_position(
    const char *json,
    const evo_project_json_token_t *tokens,
    size_t token_count,
    size_t object_index,
    const evo_clang_source_t *source,
    uint32_t *line,
    uint32_t *column)
{
    size_t location;
    size_t value;
    uint64_t offset;

    return evo_clang_object_member(
               json, tokens, token_count, object_index, "loc", &location) == 1 &&
           tokens[location].type == EVO_PROJECT_JSON_OBJECT &&
           evo_clang_object_member(
               json, tokens, token_count, location, "includedFrom", &value) !=
               1 &&
           evo_clang_object_member(
               json, tokens, token_count, location, "offset", &value) == 1 &&
           evo_project_json_parse_u64(json, &tokens[value], &offset) &&
           offset < source->size &&
           evo_clang_position(source, (size_t)offset, line, column);
}

static bool evo_clang_object_has_descendant_kind(
    const char *json,
    const evo_project_json_token_t *tokens,
    size_t token_count,
    size_t object_index,
    const char *kind,
    size_t maximum_bytes)
{
    size_t index;

    for (index = object_index + 1U;
         index < token_count && tokens[index].start < tokens[object_index].end;
         index += 1U) {
        char *observed;

        if (tokens[index].type != EVO_PROJECT_JSON_OBJECT) {
            continue;
        }
        observed = evo_clang_string_member(
            json, tokens, token_count, index, "kind", maximum_bytes);
        if (observed != NULL) {
            const bool matched = strcmp(observed, kind) == 0;

            evo_project_release(observed);
            if (matched) {
                return true;
            }
        }
    }
    return false;
}

static bool evo_clang_identity_exists(
    const evo_project_clang_analysis_context_t *context,
    const char *identity)
{
    size_t index;

    for (index = 0U; index < context->declaration_count; index += 1U) {
        if (strcmp(context->declarations[index].identity, identity) == 0) {
            return true;
        }
    }
    return false;
}

static evo_project_analysis_status_t evo_clang_append_function(
    const evo_project_analysis_request_t *request,
    const evo_project_compilation_record_t *unit,
    const char *json,
    const evo_project_json_token_t *tokens,
    size_t token_count,
    size_t object_index,
    const evo_clang_source_t *source,
    evo_project_clang_analysis_context_t *context)
{
    char *name = NULL;
    char *storage = NULL;
    char *location_identity = NULL;
    char *declaration_identity = NULL;
    uint32_t line;
    uint32_t column;
    bool definition;
    evo_project_linkage_t linkage;
    evo_project_source_location_record_t location = {0};
    evo_project_declaration_record_t declaration = {0};

    if (!evo_clang_function_position(
            json, tokens, token_count, object_index, source, &line, &column)) {
        return EVO_PROJECT_ANALYSIS_SUCCESS;
    }
    name = evo_clang_string_member(
        json,
        tokens,
        token_count,
        object_index,
        "name",
        request->limits.max_string_bytes);
    if (name == NULL) {
        return EVO_PROJECT_ANALYSIS_SUCCESS;
    }
    location_identity = evo_clang_format_identity(
        request->limits.max_string_bytes,
        "clang-location-v1",
        unit->file,
        line,
        column,
        name);
    declaration_identity = evo_clang_format_identity(
        request->limits.max_string_bytes,
        "clang-function-v1",
        unit->file,
        line,
        column,
        name);
    if (location_identity == NULL || declaration_identity == NULL) {
        evo_project_release(name);
        evo_project_release(location_identity);
        evo_project_release(declaration_identity);
        return EVO_PROJECT_ANALYSIS_ERROR_RESOURCE_LIMIT;
    }
    if (evo_clang_identity_exists(context, declaration_identity)) {
        evo_project_release(name);
        evo_project_release(location_identity);
        evo_project_release(declaration_identity);
        return EVO_PROJECT_ANALYSIS_SUCCESS;
    }
    if (context->source_location_count >= context->source_location_capacity ||
        context->declaration_count >= context->declaration_capacity) {
        evo_project_release(name);
        evo_project_release(location_identity);
        evo_project_release(declaration_identity);
        return EVO_PROJECT_ANALYSIS_ERROR_RESOURCE_LIMIT;
    }
    storage = evo_clang_string_member(
        json,
        tokens,
        token_count,
        object_index,
        "storageClass",
        request->limits.max_string_bytes);
    linkage = storage != NULL && strcmp(storage, "static") == 0
                  ? EVO_PROJECT_LINKAGE_INTERNAL
                  : EVO_PROJECT_LINKAGE_EXTERNAL;
    definition = evo_clang_object_has_descendant_kind(
        json,
        tokens,
        token_count,
        object_index,
        "CompoundStmt",
        request->limits.max_string_bytes);
    location.identity = location_identity;
    location.file = evo_clang_duplicate(unit->file);
    location.line = line;
    location.column = column;
    location.end_line = line;
    location.end_column = column;
    location.kind = EVO_PROJECT_LOCATION_SPELLING;
    if (location.file == NULL) {
        evo_project_release(name);
        evo_project_release(storage);
        evo_project_release(location_identity);
        evo_project_release(declaration_identity);
        return EVO_PROJECT_ANALYSIS_ERROR_OUT_OF_MEMORY;
    }
    declaration.identity = declaration_identity;
    declaration.name = name;
    declaration.translation_unit = evo_clang_duplicate(unit->file);
    declaration.location_identity = location_identity;
    declaration.kind = EVO_PROJECT_DECLARATION_FUNCTION;
    declaration.linkage = linkage;
    declaration.definition = definition;
    if (declaration.translation_unit == NULL) {
        evo_clang_release_location(&location);
        evo_project_release((void *)declaration.identity);
        evo_project_release((void *)declaration.name);
        evo_project_release(storage);
        return EVO_PROJECT_ANALYSIS_ERROR_OUT_OF_MEMORY;
    }
    context->source_locations[context->source_location_count] = location;
    context->source_location_count += 1U;
    context->declarations[context->declaration_count] = declaration;
    context->declaration_count += 1U;
    evo_project_release(storage);
    return EVO_PROJECT_ANALYSIS_SUCCESS;
}

typedef struct evo_clang_scan_context {
    const evo_project_analysis_request_t *request;
    const evo_project_compilation_record_t *unit;
    const char *json;
    const evo_project_json_token_t *tokens;
    size_t token_count;
    const evo_clang_source_t *source;
    evo_project_clang_analysis_context_t *output;
    evo_project_analysis_status_t status;
} evo_clang_scan_context_t;

static char *evo_clang_eligibility_message(
    const evo_project_clang_ast_eligibility_t *found)
{
    static const char *const operators[] = {
        NULL,
        "add",
        "bitwise-and",
        "bitwise-or",
        "bitwise-xor",
        "multiply",
        "subtract"};
    static const char *const contexts[] = {
        NULL, "do-while", "for", "if", "while"};
    char message[256];
    int written;

    if (found->operator_kind > EVO_PROJECT_TRANSFORMATION_OPERATOR_NONE &&
        found->operator_kind <= EVO_PROJECT_TRANSFORMATION_OPERATOR_SUBTRACT) {
        written = evo_project_format(
            message,
            sizeof(message),
            "%s@1 operator=%s",
            found->transformation_identity,
            operators[found->operator_kind]);
    } else if (
        found->condition_context > EVO_PROJECT_TRANSFORMATION_CONDITION_NONE &&
        found->condition_context <= EVO_PROJECT_TRANSFORMATION_CONDITION_WHILE) {
        written = evo_project_format(
            message,
            sizeof(message),
            "%s@1 context=%s",
            found->transformation_identity,
            contexts[found->condition_context]);
    } else if (found->shift > 0U) {
        written = evo_project_format(
            message,
            sizeof(message),
            "%s@1 maximum-shift=%u",
            found->transformation_identity,
            (unsigned int)found->shift);
    } else {
        written = evo_project_format(
            message, sizeof(message), "%s@1", found->transformation_identity);
    }
    return written <= 0 || (size_t)written >= sizeof(message)
               ? NULL
               : evo_clang_duplicate(message);
}

static bool evo_clang_contains_comment_or_directive(
    const evo_clang_source_t *source,
    evo_project_transformation_byte_range_t range)
{
    size_t index;

    for (index = range.start; index < range.end; index += 1U) {
        if (source->bytes[index] == (unsigned char)'#' ||
            (source->bytes[index] == (unsigned char)'/' &&
             index + 1U < range.end &&
             (source->bytes[index + 1U] == (unsigned char)'/' ||
              source->bytes[index + 1U] == (unsigned char)'*'))) {
            return true;
        }
    }
    return false;
}

static bool evo_clang_eligibility_known(
    const evo_project_clang_analysis_context_t *context,
    const char *location_identity)
{
    size_t index;

    for (index = 0U; index < context->optimization_record_count; index += 1U) {
        if (strcmp(
                context->optimization_records[index].location_identity,
                location_identity) == 0) {
            return true;
        }
    }
    return false;
}

static bool evo_clang_append_eligibility(
    const evo_project_clang_ast_eligibility_t *found,
    void *opaque)
{
    evo_clang_scan_context_t *scan = opaque;
    evo_project_clang_analysis_context_t *output = scan->output;
    const size_t maximum = scan->request->limits.max_string_bytes;
    evo_project_source_location_record_t location = {
        .kind = EVO_PROJECT_LOCATION_SPELLING};
    evo_project_optimization_record_t record = {
        .disposition = EVO_PROJECT_OPTIMIZATION_MISSED};
    uint32_t function_line;
    uint32_t function_column;
    char *function_name = NULL;

    if (!evo_clang_function_position(
            scan->json,
            scan->tokens,
            scan->token_count,
            found->function_token,
            scan->source,
            &function_line,
            &function_column) ||
        found->target.end > scan->source->size ||
        evo_clang_contains_comment_or_directive(scan->source, found->target)) {
        return true;
    }
    if (!evo_clang_position(
            scan->source, found->target.start, &location.line, &location.column) ||
        !evo_clang_position(
            scan->source,
            found->target.end,
            &location.end_line,
            &location.end_column)) {
        scan->status = EVO_PROJECT_ANALYSIS_ERROR_RESOURCE_LIMIT;
        return false;
    }
    function_name = evo_clang_string_member(
        scan->json,
        scan->tokens,
        scan->token_count,
        found->function_token,
        "name",
        maximum);
    location.file = evo_clang_duplicate(scan->unit->file);
    location.identity = evo_clang_format_identity(
        maximum,
        "clang-node-v1",
        scan->unit->file,
        location.line,
        location.column,
        found->transformation_identity);
    record.identity = evo_clang_format_identity(
        maximum,
        "evo-eligibility-v1",
        scan->unit->file,
        location.line,
        location.column,
        found->transformation_identity);
    record.pass_name = evo_clang_duplicate(EVO_PROJECT_ELIGIBILITY_PASS_NAME);
    record.location_identity = evo_clang_duplicate(location.identity);
    record.message = evo_clang_eligibility_message(found);
    if (function_name != NULL) {
        record.function_identity = evo_clang_format_identity(
            maximum,
            "clang-function-v1",
            scan->unit->file,
            function_line,
            function_column,
            function_name);
    }
    evo_project_release(function_name);
    if (location.file == NULL || location.identity == NULL ||
        record.identity == NULL || record.pass_name == NULL ||
        record.location_identity == NULL || record.message == NULL ||
        record.function_identity == NULL ||
        output->source_location_count >= output->source_location_capacity ||
        output->optimization_record_count >=
            output->optimization_record_capacity) {
        scan->status = EVO_PROJECT_ANALYSIS_ERROR_RESOURCE_LIMIT;
        evo_clang_release_location(&location);
        evo_clang_release_optimization(&record);
        return false;
    }
    if (evo_clang_eligibility_known(output, location.identity)) {
        evo_clang_release_location(&location);
        evo_clang_release_optimization(&record);
        return true;
    }
    output->source_locations[output->source_location_count++] = location;
    output->optimization_records[output->optimization_record_count++] = record;
    return true;
}

static evo_project_analysis_status_t evo_clang_scan_eligibility(
    evo_clang_scan_context_t *scan,
    evo_project_json_token_t *tokens)
{
    const evo_project_transformation_status_t status =
        evo_project_clang_ast_scan(
            scan->json,
            tokens,
            scan->token_count,
            scan->request->limits.max_string_bytes,
            evo_clang_append_eligibility,
            scan);

    if (scan->status != EVO_PROJECT_ANALYSIS_SUCCESS) {
        return scan->status;
    }
    return status == EVO_PROJECT_TRANSFORMATION_SUCCESS
               ? EVO_PROJECT_ANALYSIS_SUCCESS
               : EVO_PROJECT_ANALYSIS_ERROR_PROVIDER;
}

static evo_project_analysis_status_t evo_clang_parse_ast(
    const evo_project_analysis_request_t *request,
    const evo_project_compilation_record_t *unit,
    const evo_clang_source_t *source,
    const char *json,
    size_t json_size,
    evo_project_clang_analysis_context_t *context)
{
    evo_project_json_token_t *tokens;
    size_t token_capacity;
    size_t token_count = 0U;
    size_t index;
    evo_project_json_status_t json_status;

    if (json == NULL || json_size == 0U || json_size == SIZE_MAX) {
        return EVO_PROJECT_ANALYSIS_ERROR_PROVIDER;
    }
    token_capacity = evo_project_json_token_bound(json, json_size);
    if (token_capacity > SIZE_MAX / sizeof(*tokens)) {
        return EVO_PROJECT_ANALYSIS_ERROR_RESOURCE_LIMIT;
    }
    tokens = evo_project_allocate_zeroed(token_capacity, sizeof(*tokens));
    if (tokens == NULL) {
        return EVO_PROJECT_ANALYSIS_ERROR_OUT_OF_MEMORY;
    }
    json_status = evo_project_json_parse(
        json,
        json_size,
        tokens,
        token_capacity,
        256U,
        &token_count);
    if (json_status != EVO_PROJECT_JSON_SUCCESS || token_count == 0U) {
        evo_project_release(tokens);
        return json_status == EVO_PROJECT_JSON_OUT_OF_MEMORY
                   ? EVO_PROJECT_ANALYSIS_ERROR_OUT_OF_MEMORY
                   : (json_status == EVO_PROJECT_JSON_RESOURCE_LIMIT
                          ? EVO_PROJECT_ANALYSIS_ERROR_RESOURCE_LIMIT
                          : EVO_PROJECT_ANALYSIS_ERROR_PROVIDER);
    }
    for (index = 0U; index < token_count; index += 1U) {
        char *kind;
        evo_project_analysis_status_t status;

        if (tokens[index].type != EVO_PROJECT_JSON_OBJECT) {
            continue;
        }
        kind = evo_clang_string_member(
            json,
            tokens,
            token_count,
            index,
            "kind",
            request->limits.max_string_bytes);
        if (kind == NULL) {
            continue;
        }
        if (strcmp(kind, "FunctionDecl") != 0) {
            evo_project_release(kind);
            continue;
        }
        evo_project_release(kind);
        status = evo_clang_append_function(
            request, unit, json, tokens, token_count, index, source, context);
        if (status != EVO_PROJECT_ANALYSIS_SUCCESS) {
            evo_project_release(tokens);
            return status;
        }
    }
    {
        evo_clang_scan_context_t scan = {
            .request = request,
            .unit = unit,
            .json = json,
            .tokens = tokens,
            .token_count = token_count,
            .source = source,
            .output = context,
            .status = EVO_PROJECT_ANALYSIS_SUCCESS};
        const evo_project_analysis_status_t status =
            evo_clang_scan_eligibility(&scan, tokens);

        evo_project_release(tokens);
        return status;
    }
}

static evo_project_analysis_status_t evo_clang_analyze_unit(
    const evo_project_analysis_request_t *request,
    const evo_project_compilation_record_t *unit,
    evo_project_clang_analysis_context_t *context)
{
    static const char *const environment[] = {"LANG=C", "LC_ALL=C"};
    char **arguments;
    size_t argument_count = 0U;
    evo_project_sandbox_command_t command;
    evo_project_sandbox_result_t sandbox = {0};
    evo_project_sandbox_status_t sandbox_status;
    evo_clang_source_t source = {0};
    evo_project_analysis_status_t status;

    arguments = evo_clang_build_arguments(request, unit, &argument_count);
    if (arguments == NULL) {
        return EVO_PROJECT_ANALYSIS_ERROR_UNSUPPORTED_EVIDENCE;
    }
    command = (evo_project_sandbox_command_t){
        .schema_version = EVO_PROJECT_SANDBOX_SCHEMA_VERSION,
        .workspace_path = request->snapshot_path,
        .working_directory = unit->directory,
        .argument_count = argument_count,
        .arguments = (const char *const *)arguments,
        .environment_count = sizeof(environment) / sizeof(environment[0]),
        .environment = environment,
        .limits = {
            .cpu_time_ms = request->timeout_ms,
            .address_space_bytes = request->max_memory_bytes,
            .descendant_process_count = request->max_processes,
            .storage_bytes = request->max_storage_bytes,
            .output_bytes = request->max_output_bytes,
            .wall_timeout_ms = request->timeout_ms,
            .network_access = false,
        },
        .cancel_requested = request->cancel_requested,
    };
    sandbox_status = evo_project_sandbox_run(&command, &sandbox);
    evo_project_release(arguments);
    if (sandbox_status == EVO_PROJECT_SANDBOX_ERROR_CLEANUP) {
        evo_project_sandbox_result_destroy(&sandbox);
        return EVO_PROJECT_ANALYSIS_ERROR_CLEANUP;
    }
    if (sandbox_status == EVO_PROJECT_SANDBOX_ERROR_OUT_OF_MEMORY) {
        evo_project_sandbox_result_destroy(&sandbox);
        return EVO_PROJECT_ANALYSIS_ERROR_OUT_OF_MEMORY;
    }
    if (sandbox_status == EVO_PROJECT_SANDBOX_ERROR_RESOURCE_LIMIT || sandbox.resource_exhausted) {
        evo_project_sandbox_result_destroy(&sandbox);
        return EVO_PROJECT_ANALYSIS_ERROR_RESOURCE_LIMIT;
    }
    if (sandbox_status != EVO_PROJECT_SANDBOX_SUCCESS || !sandbox.completed ||
        sandbox.exit_code != 0 || sandbox.resource_exhausted || sandbox.signaled ||
        sandbox.stdout_text == NULL || sandbox.stdout_bytes == 0U) {
        evo_project_sandbox_result_destroy(&sandbox);
        return EVO_PROJECT_ANALYSIS_ERROR_PROVIDER;
    }
    status = evo_clang_source_open(request, unit->file, &source);
    if (status == EVO_PROJECT_ANALYSIS_SUCCESS) {
        status = evo_clang_parse_ast(
            request,
            unit,
            &source,
            sandbox.stdout_text,
            sandbox.stdout_bytes,
            context);
        evo_project_release(source.bytes);
    }
    evo_project_sandbox_result_destroy(&sandbox);
    return status;
}

evo_project_analysis_status_t evo_project_clang_analysis_provider(
    const evo_project_analysis_request_t *request,
    void *opaque,
    evo_project_analysis_provider_result_t *result)
{
    evo_project_clang_analysis_context_t *context = opaque;
    const evo_project_provider_record_t *provider;
    size_t index;
    evo_project_analysis_status_t status;

    if (request == NULL || context == NULL || result == NULL ||
        request->schema_version != EVO_PROJECT_ANALYSIS_SCHEMA_VERSION ||
        request->snapshot_path == NULL || request->compilation_unit_count == 0U ||
        request->compilation_units == NULL || request->provider_identity == NULL ||
        strcmp(request->provider_identity, EVO_PROJECT_PROVIDER_CLANG_ANALYSIS_ID) != 0 ||
        request->network_access || request->timeout_ms == 0U ||
        request->max_memory_bytes == 0U || request->max_processes == 0U ||
        request->max_storage_bytes == 0U || request->max_output_bytes == 0U) {
        return EVO_PROJECT_ANALYSIS_ERROR_INVALID_ARGUMENT;
    }
    provider = evo_project_provider_find(EVO_PROJECT_PROVIDER_CLANG_ANALYSIS_ID);
    if (provider == NULL || !evo_project_provider_available(provider) ||
        !evo_project_sandbox_available()) {
        return EVO_PROJECT_ANALYSIS_ERROR_PROVIDER;
    }
    evo_project_clang_analysis_context_destroy(context);
    if (!evo_clang_context_prepare(request, context)) {
        return EVO_PROJECT_ANALYSIS_ERROR_OUT_OF_MEMORY;
    }
    for (index = 0U; index < request->compilation_unit_count; index += 1U) {
        status = evo_clang_analyze_unit(
            request, &request->compilation_units[index], context);
        if (status != EVO_PROJECT_ANALYSIS_SUCCESS) {
            evo_project_clang_analysis_context_destroy(context);
            return status;
        }
    }
    if (context->source_location_count == 0U || context->declaration_count == 0U) {
        evo_project_clang_analysis_context_destroy(context);
        return EVO_PROJECT_ANALYSIS_ERROR_INCONSISTENT_EVIDENCE;
    }
    *result = (evo_project_analysis_provider_result_t){0};
    result->schema_version = EVO_PROJECT_ANALYSIS_SCHEMA_VERSION;
    result->completed = true;
    result->source_location_count = context->source_location_count;
    result->source_locations = context->source_locations;
    result->declaration_count = context->declaration_count;
    result->declarations = context->declarations;
    result->optimization_record_count = context->optimization_record_count;
    result->optimization_records = context->optimization_record_count == 0U
                                       ? NULL
                                       : context->optimization_records;
    return EVO_PROJECT_ANALYSIS_SUCCESS;
}
