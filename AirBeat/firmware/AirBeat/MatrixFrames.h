#ifndef AIRBEAT_MATRIX_FRAMES_H
#define AIRBEAT_MATRIX_FRAMES_H

#include <stdint.h>
#include <string.h>

class MatrixFrames {
 public:
  uint8_t heights[6] = {1, 1, 1, 1, 1, 1};

  bool feed(char ch, uint32_t now) {
    if (ch != '\n') {
      if (!discard) {
        if (ch == '\0' || length == sizeof(line)) discard = true;
        else line[length++] = ch;
      }
      return false;
    }

    if (length && line[length - 1] == '\r') --length;
    bool accepted = !discard && apply(now);
    length = 0;
    discard = false;
    return accepted;
  }

  void expire(uint32_t now) {
    if (live && now - lastFrame >= 750UL) {
      for (uint8_t &height : heights) height = 1;
      live = false;
    }
  }

 private:
  char line[16];
  uint8_t length = 0;
  bool discard = false;
  bool live = false;
  uint32_t lastFrame = 0;

  bool apply(uint32_t now) {
    if (length != 15 || memcmp(line, "ABM,", 4) != 0) return false;
    for (uint8_t i = 0; i < 6; ++i) {
      char digit = line[4 + 2 * i];
      if (digit < '0' || digit > '6' || (i < 5 && line[5 + 2 * i] != ',')) return false;
    }
    for (uint8_t i = 0; i < 6; ++i) heights[i] = line[4 + 2 * i] - '0';
    lastFrame = now;
    live = true;
    return true;
  }
};

#endif

