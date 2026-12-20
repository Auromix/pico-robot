#pragma once
#include "CoreMinimal.h"

// Pelvis, left ankle, right ankle in OpenXR tracking space, in UE centimetres.
// Optional body estimates, never inferred from controller or HMD positions.
struct FPicoBodyFrame {
    FTransform Joints[3];
    uint32 Mask = 0;
};
PICOBODY_API FPicoBodyFrame PicoBodyInput(bool bEnable);
