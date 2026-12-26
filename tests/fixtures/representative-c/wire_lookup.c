/*
 * SPDX-FileCopyrightText: 2026 Donovan Worrell and Just a Geek LLC
 * SPDX-License-Identifier: Apache-2.0
 *
 * Command line for the unmodified fpgatools wire tables in wire_pins.c.
 * Without arguments it checks them; with a count it repeats the lookups.
 */
#include "model.h"

typedef void lookup(enum extra_wires wire, int *tile, int *position);

/* Every wire must have a place of its own inside the 4 tiles. */
static int check_range(lookup *find, int first, int last, int width)
{
    int seen[4 * 63] = {0};
    int wire;

    for (wire = first; wire <= last; wire++) {
        int tile = -1;
        int position = -1;

        find((enum extra_wires)(MW + wire), &tile, &position);
        if (tile < 0 || tile > 3 || position < 0 || position >= width || seen[tile * width + position]) {
            return 0;
        }
        seen[tile * width + position] = 1;
    }
    return 1;
}

/* Places read by hand from the published tables. */
static int check_place(lookup *find, int wire, int expected_tile, int expected_position)
{
    int tile = -1;
    int position = -1;

    find((enum extra_wires)(MW + wire), &tile, &position);
    return tile == expected_tile && position == expected_position;
}

int main(int argc, char **argv)
{
    long rounds = argc > 1 ? strtol(argv[1], NULL, 10) : 0;
    long total = 0;
    long round;

    if (!check_range(fdev_macc_inbit, MI_OPMODE0, MI_D17, 63) ||
        !check_range(fdev_macc_outbit, MO_FIRST, MO_LAST, 24) ||
        !check_place(fdev_macc_inbit, MI_A12, 3, 1) || !check_place(fdev_macc_inbit, MI_C1, 0, 62) ||
        !check_place(fdev_macc_outbit, MO_P37, 3, 0) || !check_place(fdev_macc_outbit, MO_M8, 0, 23)) {
        return 1;
    }
    for (round = 0; round < rounds; round++) {
        int wire;

        for (wire = MO_FIRST; wire <= MO_LAST; wire++) {
            int tile = 0;
            int position = 0;

            fdev_macc_outbit((enum extra_wires)(MW + wire), &tile, &position);
            total += tile * 24 + position;
        }
    }
    return total % (rounds > 0 ? rounds : 1) == 0 ? 0 : 1;
}
