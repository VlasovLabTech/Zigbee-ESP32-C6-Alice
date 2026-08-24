#pragma once

#include <Arduino.h>
#include <Preferences.h>

#include "DeviceState.h"

namespace zd {

class StateStore {
 public:
  bool begin(DeviceState &state);
  void markDirty(uint32_t quietPeriodMs);
  void service(const DeviceState &state);
  bool saveNow(const DeviceState &state);
  bool reset();

  bool loadedValidSnapshot() const { return loadedValidSnapshot_; }
  bool hasSavedSnapshot() const { return haveSavedSnapshot_; }
  bool isDirty() const { return dirty_; }
  uint32_t writeCount() const { return writeCount_; }
  uint32_t writeFailureCount() const { return writeFailureCount_; }
  uint32_t rejectedSnapshotCount() const { return rejectedSnapshotCount_; }
  uint32_t lastSequence() const {
    return haveSavedSnapshot_ ? lastSaved_.sequence : 0;
  }

 private:
  struct __attribute__((packed)) Snapshot {
    uint32_t magic;
    uint16_t schemaVersion;
    uint16_t snapshotSize;
    uint32_t configFingerprint;
    uint32_t sequence;
    uint16_t stateMask;
    uint8_t dimmableLevel[kDimmableCount];
    uint8_t rgbLevel;
    uint8_t red;
    uint8_t green;
    uint8_t blue;
    uint32_t crc32;
  };

  static_assert(sizeof(Snapshot) <= 64,
                "Application state should remain a compact NVS blob");

  static constexpr uint32_t kMagic = 0x5453445AUL;  // "ZDST" in little endian.
  static constexpr uint16_t kSchemaVersion = 1;
  static constexpr char kNamespace[] = "zd-state";
  static constexpr char kSnapshotKey[] = "snapshot";

  static uint32_t calculateCrc(const Snapshot &snapshot);
  static Snapshot encode(const DeviceState &state, uint32_t sequence);
  static void decode(const Snapshot &snapshot, DeviceState &state);
  static bool sameState(const Snapshot &left, const Snapshot &right);
  static bool deadlineReached(uint32_t now, uint32_t deadline);
  bool validate(const Snapshot &snapshot) const;
  void scheduleRetry();

  Preferences preferences_;
  Snapshot lastSaved_ = {};
  bool preferencesOpen_ = false;
  bool loadedValidSnapshot_ = false;
  bool haveSavedSnapshot_ = false;
  bool dirty_ = false;
  uint32_t quietDeadlineMs_ = 0;
  uint32_t hardDeadlineMs_ = 0;
  uint32_t writeCount_ = 0;
  uint32_t writeFailureCount_ = 0;
  uint32_t rejectedSnapshotCount_ = 0;
};

}  // namespace zd
