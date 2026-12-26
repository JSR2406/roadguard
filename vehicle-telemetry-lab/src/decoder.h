#ifndef TELEMETRY_DECODER_H
#define TELEMETRY_DECODER_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
typedef enum { DEC_OK, DEC_UNKNOWN_ID, DEC_BAD_LENGTH, DEC_BAD_VALUE } dec_status;
typedef struct { uint16_t speed_tenths; int16_t temp_tenths; uint8_t sequence; } telemetry;
dec_status decode_demo_frame(uint32_t id, const uint8_t *bytes, size_t len, telemetry *out);
#ifdef __cplusplus
}
#endif
#endif
