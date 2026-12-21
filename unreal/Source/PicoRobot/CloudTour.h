#pragma once
#include "CoreMinimal.h"

#if WITH_EDITOR
class UCameraComponent;
namespace pr {
struct Interactor;
}
namespace robotview {
struct FBenchView;

// Offline, synthetic cameras in an editor process. Never reads the headset,
// a user layout or a companion. One instance belongs to one offscreen run.
class FCloudTour {
  public:
    FCloudTour();
    void Tick(FBenchView& View, pr::Interactor& Op, UCameraComponent* Lens, double Now);

  private:
    void End(bool bPassed);
    FString Directory;
    int32 Frame = 0, LastShot = -1, Robot = -1, Stride = 1, Wait = 0;
    bool bPending = false, bReady = false, bEnd = false, bContact = false;
    float Peak = 0;
    double PendingSince = 0;
};
} // namespace robotview
#endif
