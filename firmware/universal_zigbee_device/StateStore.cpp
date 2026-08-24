#include "StateStore.h"

#include <cstddef>
#include <cstring>

#include "DeviceConfig.h"

namespace zd {

constexpr char StateStore::kNamespace[];
constexpr char StateStore::kSnapshotKey[];

bool StateStore::begin(DeviceState &state) {
  preferencesOpen_ = preferences_.begin(kNamespace, false);
  if (!preferencesOpen_) {
    Serial.println("[state] ERROR: cannot open Preferences namespace");
    return false;
  }

  const size_t storedSize = preferences_.getBytesLength(kSnapshotKey);
  if (storedSize == 0) {
    Serial.println("[state] No saved application state; using defaults");
    return true;
  }

  Snapshot candidate = {};
  if (storedSize != sizeof(candidate) ||
      preferences_.getBytes(kSnapshotKey, &candidate, sizeof(candidate)) != sizeof(candidate) ||
      !validate(candidate)) {
    ++rejectedSnapshotCount_;
    Serial.println("[state] WARNING: saved snapshot rejected; using safe defaults");
    return true;
  }

  decode(candidate, state);
  lastSaved_ = candidate;
  haveSavedSnapshot_ = true;
  loadedValidSnapshot_ = true;

#if ZD_RESTORE_LIGHTS == ZD_FORCE_OFF
  for (bool &value : state.onOff) {
    value = false;
  }
  for (bool &value : state.dimmableOn) {
    value = false;
  }
  state.rgbOn = false;
#endif

  Serial.printf("[state] Restored valid snapshot, sequence=%lu\n",
                static_cast<unsigned long>(candidate.sequence));
  return true;
}

void StateStore::markDirty(uint32_t quietPeriodMs) {
  const uint32_t now = millis();
  quietDeadlineMs_ = now + quietPeriodMs;
  if (!dirty_) {
    dirty_ = true;
    hardDeadlineMs_ = now + kSaveHardDeadlineMs;
  }
}

void StateStore::service(const DeviceState &state) {
  if (!dirty_) {
    return;
  }

  const uint32_t now = millis();
  if (deadlineReached(now, quietDeadlineMs_) || deadlineReached(now, hardDeadlineMs_)) {
    saveNow(state);
  }
}

bool StateStore::saveNow(const DeviceState &state) {
  if (!preferencesOpen_) {
    Serial.println("[state] ERROR: Preferences is not available");
    scheduleRetry();
    return false;
  }

  const uint32_t nextSequence = haveSavedSnapshot_ ? lastSaved_.sequence + 1 : 1;
  Snapshot candidate = encode(state, nextSequence);

  if (haveSavedSnapshot_ && sameState(candidate, lastSaved_)) {
    dirty_ = false;
    Serial.println("[state] Snapshot unchanged; flash write skipped");
    return true;
  }

  const size_t written = preferences_.putBytes(kSnapshotKey, &candidate, sizeof(candidate));
  if (written != sizeof(candidate)) {
    Serial.printf("[state] ERROR: wrote %u of %u bytes\n",
                  static_cast<unsigned>(written), static_cast<unsigned>(sizeof(candidate)));
    scheduleRetry();
    return false;
  }

  lastSaved_ = candidate;
  haveSavedSnapshot_ = true;
  dirty_ = false;
  ++writeCount_;
  Serial.printf("[state] Snapshot saved, sequence=%lu\n",
                static_cast<unsigned long>(candidate.sequence));
  return true;
}

bool StateStore::reset() {
  dirty_ = false;
  haveSavedSnapshot_ = false;
  loadedValidSnapshot_ = false;
  lastSaved_ = {};
  if (!preferencesOpen_) {
    return false;
  }
  if (!preferences_.isKey(kSnapshotKey)) {
    return true;
  }
  return preferences_.remove(kSnapshotKey);
}

uint32_t StateStore::calculateCrc(const Snapshot &snapshot) {
  const auto *bytes = reinterpret_cast<const uint8_t *>(&snapshot);
  const size_t length = offsetof(Snapshot, crc32);
  uint32_t crc = 0xFFFFFFFFUL;
  for (size_t index = 0; index < length; ++index) {
    crc ^= bytes[index];
    for (uint8_t bit = 0; bit < 8; ++bit) {
      crc = (crc >> 1) ^ (0xEDB88320UL & (0U - (crc & 1U)));
    }
  }
  return ~crc;
}

StateStore::Snapshot StateStore::encode(const DeviceState &state, uint32_t sequence) {
  Snapshot snapshot = {};
  snapshot.magic = kMagic;
  snapshot.schemaVersion = kSchemaVersion;
  snapshot.snapshotSize = sizeof(snapshot);
  snapshot.configFingerprint = kConfigFingerprint;
  snapshot.sequence = sequence;

  for (uint8_t index = 0; index < kOnOffCount; ++index) {
    if (state.onOff[index]) {
      snapshot.stateMask |= 1U << index;
    }
  }
  for (uint8_t index = 0; index < kDimmableCount; ++index) {
    if (state.dimmableOn[index]) {
      snapshot.stateMask |= 1U << (kOnOffCount + index);
    }
    snapshot.dimmableLevel[index] = state.dimmableLevel[index];
  }
  if (state.rgbOn) {
    snapshot.stateMask |= 1U << (kOnOffCount + kDimmableCount);
  }
  snapshot.rgbLevel = state.rgbLevel;
  snapshot.red = state.red;
  snapshot.green = state.green;
  snapshot.blue = state.blue;
  snapshot.crc32 = calculateCrc(snapshot);
  return snapshot;
}

void StateStore::decode(const Snapshot &snapshot, DeviceState &state) {
  for (uint8_t index = 0; index < kOnOffCount; ++index) {
    state.onOff[index] = (snapshot.stateMask & (1U << index)) != 0;
  }
  for (uint8_t index = 0; index < kDimmableCount; ++index) {
    state.dimmableOn[index] =
        (snapshot.stateMask & (1U << (kOnOffCount + index))) != 0;
    state.dimmableLevel[index] = snapshot.dimmableLevel[index];
  }
  state.rgbOn =
      (snapshot.stateMask & (1U << (kOnOffCount + kDimmableCount))) != 0;
  state.rgbLevel = snapshot.rgbLevel;
  state.red = snapshot.red;
  state.green = snapshot.green;
  state.blue = snapshot.blue;
}

bool StateStore::sameState(const Snapshot &left, const Snapshot &right) {
  return left.configFingerprint == right.configFingerprint &&
         left.stateMask == right.stateMask &&
         std::memcmp(left.dimmableLevel, right.dimmableLevel,
                     sizeof(left.dimmableLevel)) == 0 &&
         left.rgbLevel == right.rgbLevel && left.red == right.red &&
         left.green == right.green && left.blue == right.blue;
}

bool StateStore::deadlineReached(uint32_t now, uint32_t deadline) {
  return static_cast<int32_t>(now - deadline) >= 0;
}

bool StateStore::validate(const Snapshot &snapshot) const {
  return snapshot.magic == kMagic &&
         snapshot.schemaVersion == kSchemaVersion &&
         snapshot.snapshotSize == sizeof(snapshot) &&
         snapshot.configFingerprint == kConfigFingerprint &&
         snapshot.crc32 == calculateCrc(snapshot);
}

void StateStore::scheduleRetry() {
  ++writeFailureCount_;
  dirty_ = true;
  const uint32_t retryAt = millis() + kSaveRetryDelayMs;
  quietDeadlineMs_ = retryAt;
  hardDeadlineMs_ = retryAt;
  Serial.printf("[state] Next write attempt in %lu ms\n",
                static_cast<unsigned long>(kSaveRetryDelayMs));
}

}  // namespace zd
