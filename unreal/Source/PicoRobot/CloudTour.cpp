#include "CloudTour.h"

#if WITH_EDITOR
#include "Camera/CameraComponent.h"
#include "HAL/FileManager.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "RobotView.h"
#include "UnrealClient.h"

namespace robotview {
namespace {
constexpr int32 FilmRate = 30;
constexpr int32 TicksPerSecond = 500;
static_assert(pr::physicsDt == 1.f / TicksPerSecond);

// Each take uses two eye and aim positions in station metres, and two focal
// lengths in mm on a 36 mm gate. Adjacent shots of the same rig share time.
// clang-format off
struct FRoomTake {
    const TCHAR* Name;
    int Count, Model;
    pr::Vec Eye1, Eye2, Look1, Look2;
    float Lens1, Lens2;
};

constexpr FRoomTake Takes[] = {
    {TEXT("room"),144,-1,{2.115f,-1.445f,0.705f},{3.07f,-1.045f,0.51f},{5.68f,2.68f,0.15f},{6.46f,2.65f,0.058f},21.2f,23.5f},
    {TEXT("chair"),72,-1,{2.93f,0.376f,0.29f},{3.32f,0.48f,0.129f},{4.21f,1.63f,-0.17f},{4.12f,1.77f,-0.146f},33.f,36.f},
    {TEXT("seating"),84,-1,{5.8f,0.29f,0.32f},{6.66f,0.37f,0.245f},{7.15f,2.68f,-0.061f},{7.26f,2.65f,-0.12f},29.f,31.2f},
    {TEXT("binding"),78,-1,{6.16f,0.39f,0.335f},{5.755f,0.661f,0.415f},{5.36f,1.655f,-0.286f},{5.29f,1.764f,-0.302f},42.f,43.8f},
    {TEXT("weft"),78,-1,{5.03f,1.507f,0.086f},{5.566f,1.6f,0.147f},{5.566f,2.934f,-0.017f},{5.743f,2.941f,-0.04f},48.6f,53.f},
    {TEXT("petals"),78,-1,{7.684f,1.09f,0.287f},{8.055f,1.072f,0.155f},{8.774f,2.091f,-0.11f},{8.79f,2.091f,-0.099f},37.2f,38.5f},
    {TEXT("coffee"),96,-1,{6.972f,0.937f,0.158f},{7.645f,1.063f,0.174f},{6.749f,2.13f,-0.373f},{7.016f,2.045f,-0.349f},45.f,46.5f},
    {TEXT("camera"),78,-1,{7.156f,1.778f,-0.226f},{7.475f,1.72f,-0.169f},{7.424f,2.213f,-0.409f},{7.456f,2.206f,-0.424f},57.f,63.2f},
    {TEXT("kitchen"),78,-1,{1.362f,1.2f,0.635f},{1.958f,1.101f,0.799f},{-1.825f,0.073f,0.151f},{-1.246f,0.053f,0.131f},19.5f,20.3f},
    {TEXT("tea"),60,-1,{0.148f,-0.618f,0.226f},{0.032f,-0.453f,0.163f},{-0.012f,-0.064f,0.053f},{-0.033f,-0.066f,0.047f},39.f,39.f},
    {TEXT("panda"),72,0,{1.281f,-1.301f,0.49f},{0.799f,-1.067f,0.418f},{0.003f,0.191f,0.175f},{0.f,0.111f,0.162f},35.f,37.f},
    {TEXT("panda_close"),117,0,{0.357f,-0.67f,0.242f},{0.164f,-0.645f,0.183f},{-0.059f,-0.048f,0.121f},{-0.065f,-0.044f,0.119f},45.4f,45.3f},
    {TEXT("panda_end"),87,0,{-0.241f,-1.383f,0.435f},{-0.412f,-1.658f,0.438f},{0.f,0.231f,0.204f},{0.f,0.283f,0.21f},39.f,37.f},
    {TEXT("galbot"),72,1,{1.612f,-1.373f,0.549f},{1.045f,-1.573f,0.534f},{0.007f,0.35f,0.29f},{0.007f,0.316f,0.27f},34.f,35.f},
    {TEXT("galbot_close"),117,1,{-0.398f,-0.605f,0.224f},{-0.201f,-0.629f,0.211f},{-0.083f,-0.085f,0.084f},{-0.084f,-0.075f,0.112f},42.2f,42.5f},
    {TEXT("galbot_end"),87,1,{-0.381f,-1.668f,0.47f},{0.052f,-1.856f,0.533f},{0.147f,0.262f,0.263f},{0.176f,0.268f,0.29f},33.f,34.f},
    {TEXT("unitree"),72,2,{1.269f,-0.866f,0.517f},{0.722f,-1.192f,0.464f},{0.009f,0.352f,0.177f},{0.f,0.3f,0.159f},34.f,35.f},
    {TEXT("unitree_close"),117,2,{0.175f,-0.586f,0.238f},{0.442f,-0.57f,0.168f},{-0.079f,-0.059f,0.111f},{-0.084f,-0.047f,0.117f},41.f,43.1f},
    {TEXT("unitree_end"),87,2,{-0.13f,-1.51f,0.476f},{-0.431f,-1.685f,0.469f},{0.175f,0.299f,0.188f},{0.188f,0.331f,0.198f},36.f,35.3f},
    {TEXT("outro"),105,-1,{3.925f,-0.718f,0.459f},{2.68f,-1.173f,0.682f},{6.551f,2.55f,-0.041f},{6.252f,2.52f,0.138f},24.f,22.5f},
};
// clang-format on

int32 FindRig(int32 Model) {
    constexpr std::string_view Names[] = {"franka", "galbot_g1", "unitree_g1"};
    const auto Name = Names[FMath::Max(0, Model)];
    for (int32 I = 0; I < pr::robotCount; ++I)
        if (pr::robots[I].id == Name)
            return I;
    return -1;
}
} // namespace

FCloudTour::FCloudTour() {
    FParse::Value(FCommandLine::Get(), TEXT("TourStride="), Stride);
    Stride = FMath::Clamp(Stride, 1, FilmRate);
    Directory = FPaths::ScreenShotDir() / (TEXT("CloudHome-") + FGuid::NewGuid().ToString());
    if (!IFileManager::Get().MakeDirectory(*Directory, true)) {
        End(false);
        return;
    }
    UE_LOG(LogTemp, Display, TEXT("PR_TOUR_DIR %s"), *FPaths::ConvertRelativePathToFull(Directory));
}

void FCloudTour::End(bool bPassed) {
    bEnd = true;
    UE_LOG(LogTemp, Display, TEXT("PR_CLIP_END frame=%d ok=%d"), Frame, int(bPassed));
    FPlatformMisc::RequestExitWithStatus(false, bPassed ? 0 : 7);
}

void FCloudTour::Tick(FBenchView& View, pr::Interactor& Op, UCameraComponent* Lens, double Now) {
    if (bEnd)
        return;
    auto& Cell = Op.cell;
    if (Cell.world().id != "cloud_home" || Cell.host || Cell.fault) {
        End(false);
        return;
    }
    if (bPending) {
        if (FScreenshotRequest::IsScreenshotRequested()) {
            if (Now - PendingSince > 90)
                End(false);
            return;
        }
        Frame += Stride;
        bPending = false;
    }
    int32 Remaining = Frame, Shot = 0;
    constexpr int32 Count = UE_ARRAY_COUNT(Takes);
    while (Shot < Count && Remaining >= Takes[Shot].Count) {
        Remaining -= Takes[Shot].Count;
        ++Shot;
    }
    if (Shot == Count) {
        End(true);
        return;
    }
    const auto& Take = Takes[Shot];
    if (LastShot != Shot) {
        UE_LOG(LogTemp, Display, TEXT("PR_TAKE %s frame=%d"), Take.Name, Frame);
        if (LastShot < 0 || Robot != Take.Model) {
            if (Robot >= 0) {
                UE_LOG(LogTemp, Display, TEXT("PR_LIFT %d peak=%.4f contact=%d"), Robot, Peak,
                       int(bContact));
                if (Stride == 1 && (!bContact || Peak < .12f || !Cell.paused)) {
                    End(false);
                    return;
                }
            }
            Robot = Take.Model;
            bContact = false;
            Peak = 0;
            if (!Cell.selectRobot(FindRig(Robot)) ||
                (Robot >= 0 && (!Cell.algorithm(pr::Mode::Lift) || !Cell.run(true)))) {
                End(false);
                return;
            }
        }
        Wait = LastShot < 0 ? 60 : 4;
        LastShot = Shot;
    }
    if (Robot >= 0) {
        int32 TimeInRig = Remaining;
        for (int32 J = Shot - 1; J >= 0 && Takes[J].Model == Robot; --J)
            TimeInRig += Takes[J].Count;
        // Absolute ticks avoid drift when 500 Hz is sampled at 30 fps.
        const uint64 Wanted = (TimeInRig * TicksPerSecond + FilmRate / 2) / FilmRate;
        while (Cell.state.step < Wanted && !Cell.paused) {
            const auto Previous = Cell.state.step;
            Cell.update(Now, pr::physicsDt);
            if (Cell.fault || (!Cell.paused && Cell.state.step <= Previous)) {
                End(false);
                return;
            }
            const auto I = Cell.lift.item;
            const float Height = Cell.state.objects[I].pose.p.z - Cell.saved()[I].pose.p.z;
            Peak = FMath::Max(Peak, Height);
            bContact |= Height > .1f && Cell.state.arms[Cell.arm].holding();
        }
    }
    const float T = float(Remaining) / float(Take.Count - 1);
    const float F = .53f * T + .47f * pr::smooth(T);
    const auto Eye = pr::lerp(Take.Eye1, Take.Eye2, F);
    const auto Aim = pr::lerp(Take.Look1, Take.Look2, F);
    const float Focal = FMath::Lerp(Take.Lens1, Take.Lens2, F);
    Op.menu.show(pr::Page::Hidden);
    Op.origin = {};
    Lens->SetRelativeLocation(Cm(Eye));
    Lens->SetRelativeRotation(Direction(Aim - Eye).Rotation());
    Lens->SetFieldOfView(FMath::RadiansToDegrees(2 * FMath::Atan(18.f / Focal)));
    if (!View.Render(Op, Now, Eye)) {
        End(false);
        return;
    }
    if (View.MaterialsCompiling()) {
        if (PendingSince == 0)
            PendingSince = Now;
        if (Now - PendingSince > 120)
            End(false);
        Wait = FMath::Max(Wait, 12);
        return;
    }
    PendingSince = 0;
    if (Wait > 0) {
        --Wait;
        return;
    }
    if (!bReady) {
        bReady = true;
        return;
    }
    bReady = false;
    auto Path = Directory / FString::Printf(TEXT("pico-shot-%05d.png"), Frame);
    FScreenshotRequest::RequestScreenshot(Path, false, false, false, FIntRect(), true);
    if (Frame % FilmRate == 0)
        UE_LOG(LogTemp, Display, TEXT("PR_FRAME %d t=%.3f"), Frame, Cell.state.time());
    bPending = true;
    PendingSince = Now;
}
} // namespace robotview
#endif
