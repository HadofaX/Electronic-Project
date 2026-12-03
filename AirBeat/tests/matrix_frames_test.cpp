#include <assert.h>
#include <stdint.h>
#include "../firmware/AirBeat/MatrixFrames.h"

static bool feed(MatrixFrames &frames, const char *line, uint32_t now) {
  bool accepted = false;
  while (*line) accepted |= frames.feed(*line++, now);
  return accepted;
}

int main() {
  MatrixFrames frames;
  for (uint8_t height : frames.heights) assert(height == 1);
  assert(!feed(frames, "ABM,0,2,3", 5));
  assert(feed(frames, ",4,5,6\r\n", 10));
  for (uint8_t c = 0; c < 6; ++c) assert(frames.heights[c] == (c == 0 ? 0 : c + 1));

  assert(!feed(frames, "ABM,6,5,4,3,2,7\n", 50));
  assert(!feed(frames, "ABM,6,5,4,3,2,11\n", 51));
  assert(!feed(frames, "ABM,6,5,4,3,2;1\n", 52));
  assert(!feed(frames, "AB1,6,5,4,3,2,1\n", 53));
  assert(!feed(frames, "junkABM,6,5,4,3,2,1\n", 54));
  assert(!feed(frames, "ABM,6,5,4,3,2\n", 55));
  assert(!frames.feed('\0', 56));
  assert(!feed(frames, "ABM,6,5,4,3,2,1\n", 57));
  frames.expire(759);
  assert(frames.heights[0] == 0);
  frames.expire(760);
  for (uint8_t height : frames.heights) assert(height == 1);

  const uint32_t beforeWrap = UINT32_MAX - 12;
  assert(feed(frames, "ABM,6,5,4,3,2,1\n", beforeWrap));
  frames.expire(beforeWrap + 749);
  assert(frames.heights[0] == 6);
  frames.expire(beforeWrap + 750);
  for (uint8_t height : frames.heights) assert(height == 1);
}

