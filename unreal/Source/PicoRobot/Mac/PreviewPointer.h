#pragma once

#include "CoreMinimal.h"

#if PLATFORM_MAC && !WITH_EDITOR
class APlayerController;

// The packaged Mac preview has one full-window viewport. An input device may
// send a window-relative click without moving the system-wide cursor.
class FPreviewPointer final {
  public:
    FPreviewPointer() = default;
    ~FPreviewPointer();
    FPreviewPointer(const FPreviewPointer&) = delete;
    FPreviewPointer& operator=(const FPreviewPointer&) = delete;
    void Reset();
    bool Read(APlayerController& Player, FVector& Position, FVector& Direction, bool& Down);

  private:
    void Open(APlayerController& Player);
    void* Observer = nullptr;
    FCriticalSection Mutex;
    FVector2D Point = FVector2D::ZeroVector;
    FVector2D Press = FVector2D::ZeroVector;
    bool bSample = false, bHeld = false, bPending = false;
};
#endif
