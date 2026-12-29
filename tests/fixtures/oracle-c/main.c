#include "digest.h"
#include <stdlib.h>

int main(int argc, char **argv)
{
    const unsigned long rounds = argc > 1 ? strtoul(argv[1], NULL, 10) : 1000UL;
    const uint32_t expected = argc > 2 ? (uint32_t)strtoul(argv[2], NULL, 10) : 3991672810U;
    uint32_t state = 0U;

    for (unsigned long index = 0UL; index < rounds; index += 1UL) {
        state = digest_step(state, (uint8_t)index);
    }
    return state == expected ? 0 : 1;
}
