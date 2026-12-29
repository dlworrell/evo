#ifndef DIGEST_H
#define DIGEST_H
#include <stdint.h>
uint32_t digest_step(uint32_t state, uint8_t byte);
#endif
