#include "decoder.h"
dec_status decode_demo_frame(uint32_t id, const uint8_t *bytes, size_t len, telemetry *out) {
    if (id != 0x321u) return DEC_UNKNOWN_ID;
    if (!bytes || !out || len != 5u) return DEC_BAD_LENGTH;
    const uint16_t raw_temp = (uint16_t)((uint16_t)bytes[2] << 8u | bytes[3]);
    const int32_t temp = raw_temp < 32768u ? (int32_t)raw_temp : (int32_t)raw_temp - 65536;
    const uint16_t speed = (uint16_t)((uint16_t)bytes[0] << 8u | bytes[1]);
    if (speed > 2500u || temp < -400 || temp > 1500) return DEC_BAD_VALUE;
    *out = (telemetry){speed, (int16_t)temp, bytes[4]};
    return DEC_OK;
}
