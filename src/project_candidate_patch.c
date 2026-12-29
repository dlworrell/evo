#include "internal/project_candidate_internal.h"
#include "internal/project_runtime.h"

#include <string.h>

/* Unchanged lines shown on each side of a change, as in `diff -u`. */
#define EVO_CANDIDATE_PATCH_CONTEXT 3U
/* Lines searched for the end of a change before it takes the rest of the file. */
#define EVO_CANDIDATE_PATCH_WINDOW 512U

/* One file version as line start offsets, with the end offset last. */
typedef struct evo_candidate_lines {
    const unsigned char *bytes;
    size_t count;
    size_t *starts;
} evo_candidate_lines_t;

/* Lines [before, before + removed) become [after, after + added). */
typedef struct evo_candidate_change {
    size_t before;
    size_t removed;
    size_t after;
    size_t added;
} evo_candidate_change_t;

static bool evo_candidate_lines_open(
    const unsigned char *bytes,
    size_t size,
    evo_candidate_lines_t *lines)
{
    size_t count = size > 0U && bytes[size - 1U] != (unsigned char)'\n' ? 1U : 0U;
    size_t line = 0U;
    size_t index;

    for (index = 0U; index < size; index += 1U) {
        count += bytes[index] == (unsigned char)'\n' ? 1U : 0U;
    }
    lines->starts = evo_project_allocate_zeroed(count + 1U, sizeof(*lines->starts));
    if (lines->starts == NULL) {
        return false;
    }
    lines->bytes = bytes;
    lines->count = count;
    for (index = 0U; index < size; index += 1U) {
        if (bytes[index] == (unsigned char)'\n') {
            line += 1U;
            lines->starts[line] = index + 1U;
        }
    }
    lines->starts[count] = size;
    return true;
}

static bool evo_candidate_line_equal(
    const evo_candidate_lines_t *before,
    size_t left,
    const evo_candidate_lines_t *after,
    size_t right)
{
    const size_t size = before->starts[left + 1U] - before->starts[left];

    return size == after->starts[right + 1U] - after->starts[right] &&
           memcmp(
               before->bytes + before->starts[left],
               after->bytes + after->starts[right],
               size) == 0;
}

/*
 * Find the next change at or after the two cursors. The nearest equal line
 * pair ends it. Any choice gives a correct patch; this one is deterministic.
 */
static bool evo_candidate_next_change(
    const evo_candidate_lines_t *before,
    const evo_candidate_lines_t *after,
    size_t left,
    size_t right,
    evo_candidate_change_t *change)
{
    size_t distance;

    while (left < before->count && right < after->count &&
           evo_candidate_line_equal(before, left, after, right)) {
        left += 1U;
        right += 1U;
    }
    if (left == before->count && right == after->count) {
        return false;
    }
    *change = (evo_candidate_change_t){
        left, before->count - left, right, after->count - right};
    for (distance = 1U; distance <= EVO_CANDIDATE_PATCH_WINDOW; distance += 1U) {
        size_t removed;

        for (removed = 0U; removed <= distance; removed += 1U) {
            const size_t added = distance - removed;

            if (removed < before->count - left && added < after->count - right &&
                evo_candidate_line_equal(
                    before, left + removed, after, right + added)) {
                change->removed = removed;
                change->added = added;
                return true;
            }
        }
    }
    return true;
}

static bool evo_candidate_append_lines(
    evo_candidate_buffer_t *patch,
    char prefix,
    const evo_candidate_lines_t *lines,
    size_t first,
    size_t count)
{
    size_t line;

    for (line = first; line < first + count; line += 1U) {
        const size_t start = lines->starts[line];
        const size_t end = lines->starts[line + 1U];

        if (!evo_candidate_buffer_append_bytes(patch, &prefix, 1U) ||
            !evo_candidate_buffer_append_bytes(
                patch, lines->bytes + start, end - start) ||
            (lines->bytes[end - 1U] != (unsigned char)'\n' &&
             !evo_candidate_buffer_append_text(
                 patch, "\n\\ No newline at end of file\n"))) {
            return false;
        }
    }
    return true;
}

static bool evo_candidate_append_range(
    evo_candidate_buffer_t *patch,
    const char *prefix,
    size_t first,
    size_t count)
{
    /* An empty range names the line before it, so line 0 at the file start. */
    return evo_candidate_buffer_append_text(patch, prefix) &&
           evo_candidate_buffer_append_size(patch, count == 0U ? first : first + 1U) &&
           evo_candidate_buffer_append_text(patch, ",") &&
           evo_candidate_buffer_append_size(patch, count);
}

/* Emit the hunk that starts with `change`, joining changes whose context
 * would touch. Return the first change after the hunk in `change`. */
static bool evo_candidate_append_hunk(
    evo_candidate_buffer_t *patch,
    const evo_candidate_lines_t *before,
    const evo_candidate_lines_t *after,
    evo_candidate_change_t *change,
    bool *more)
{
    const evo_candidate_change_t first = *change;
    const size_t lead = first.before < EVO_CANDIDATE_PATCH_CONTEXT
                            ? first.before
                            : EVO_CANDIDATE_PATCH_CONTEXT;
    evo_candidate_change_t last = first;
    evo_candidate_change_t next = {0};
    size_t tail;
    size_t line;

    while ((*more = evo_candidate_next_change(
                before,
                after,
                last.before + last.removed,
                last.after + last.added,
                &next)) &&
           next.before - (last.before + last.removed) <=
               2U * EVO_CANDIDATE_PATCH_CONTEXT) {
        last = next;
    }
    tail = before->count - (last.before + last.removed);
    tail = tail < EVO_CANDIDATE_PATCH_CONTEXT ? tail : EVO_CANDIDATE_PATCH_CONTEXT;
    if (!evo_candidate_append_range(
            patch,
            "@@ -",
            first.before - lead,
            last.before + last.removed + tail - (first.before - lead)) ||
        !evo_candidate_append_range(
            patch,
            " +",
            first.after - lead,
            last.after + last.added + tail - (first.after - lead)) ||
        !evo_candidate_buffer_append_text(patch, " @@\n")) {
        return false;
    }
    line = first.before - lead;
    last = first;
    for (;;) {
        const size_t end = last.before + last.removed;

        if (!evo_candidate_append_lines(
                patch, ' ', before, line, last.before - line) ||
            !evo_candidate_append_lines(
                patch, '-', before, last.before, last.removed) ||
            !evo_candidate_append_lines(
                patch, '+', after, last.after, last.added)) {
            return false;
        }
        line = end;
        if (!evo_candidate_next_change(
                before, after, end, last.after + last.added, change) ||
            (*more && change->before == next.before)) {
            break;
        }
        last = *change;
    }
    return evo_candidate_append_lines(patch, ' ', before, line, tail);
}

bool evo_candidate_append_file_patch(
    evo_candidate_buffer_t *patch,
    const char *path,
    const unsigned char *before,
    size_t before_size,
    const unsigned char *after,
    size_t after_size)
{
    evo_candidate_lines_t left = {0};
    evo_candidate_lines_t right = {0};
    evo_candidate_change_t change = {0};
    bool more = false;
    bool success =
        evo_candidate_lines_open(before, before_size, &left) &&
        evo_candidate_lines_open(after, after_size, &right) &&
        evo_candidate_buffer_append_text(patch, "diff --git a/") &&
        evo_candidate_buffer_append_text(patch, path) &&
        evo_candidate_buffer_append_text(patch, " b/") &&
        evo_candidate_buffer_append_text(patch, path) &&
        evo_candidate_buffer_append_text(patch, "\n--- a/") &&
        evo_candidate_buffer_append_text(patch, path) &&
        evo_candidate_buffer_append_text(patch, "\n+++ b/") &&
        evo_candidate_buffer_append_text(patch, path) &&
        evo_candidate_buffer_append_text(patch, "\n");

    if (success) {
        more = evo_candidate_next_change(&left, &right, 0U, 0U, &change);
    }
    while (success && more) {
        success = evo_candidate_append_hunk(patch, &left, &right, &change, &more);
    }
    evo_project_release(left.starts);
    evo_project_release(right.starts);
    return success;
}
