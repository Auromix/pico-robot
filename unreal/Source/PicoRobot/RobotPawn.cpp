#include "RobotPawn.h"
#include "Camera/CameraComponent.h"
#include "CloudTour.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "EnhancedInputComponent.h"
#include "Features/IModularFeatures.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "IHandTracker.h"
#include "IXRTrackingSystem.h"
#include "InputAction.h"
#if PLATFORM_MAC && !WITH_EDITOR
#include "Mac/PreviewPointer.h"
#endif
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/CoreDelegates.h"
#include "MotionControllerComponent.h"
#include "PicoBody.h"
#include "RobotView.h"
#include "UnrealClient.h"
#include <picorobot/local.hpp>
#if PLATFORM_ANDROID
#include "Android/AndroidApplication.h"
#include "Android/AndroidJNI.h"
#include "Android/AndroidPlatformMisc.h"
#endif

namespace {
FString LayoutFile(const pr::World& World) {
    FString Id = UTF8_TO_TCHAR(World.id.data());
    return FPaths::ProjectSavedDir() / TEXT("Layouts") / (Id + TEXT(".prl"));
}
std::string Read(const FString& Path, int32 Limit) {
    TArray<uint8> Data;
    if (IFileManager::Get().FileSize(*Path) > Limit || !FFileHelper::LoadFileToArray(Data, *Path) ||
        !Data.Num())
        return {};
    return std::string(reinterpret_cast<const char*>(Data.GetData()), Data.Num());
}
std::string ReadLayout(const pr::World& World) {
    auto Path = LayoutFile(World);
#if PLATFORM_ANDROID && UE_BUILD_SHIPPING && USE_ANDROID_FILE
    // UE 5.8 uses the private internal directory in Shipping. A Development
    // build installed under the same package and certificate used the app's
    // external files directory. Never replace a newer save or write on load.
    if (!IFileManager::Get().FileExists(*Path)) {
        FString Root = FAndroidMisc::GamePersistentDownloadDir();
        if (!Root.IsEmpty()) {
            FString Project = FApp::GetProjectName();
            Path = Root / TEXT("UnrealGame") / Project / Project / TEXT("Saved/Layouts") /
                   FPaths::GetCleanFilename(Path);
        }
    }
#endif
    // Workcell::begin validates the fingerprint, object order and every placement.
    return Read(Path, 16384);
}
bool SaveLayout(const pr::World& World, const std::string& Data) {
    auto File = LayoutFile(World);
    auto Temp = File + TEXT(".pending");
    auto& Files = IFileManager::Get();
    Files.MakeDirectory(*FPaths::GetPath(File), true);
    TArrayView<const uint8> Bytes(reinterpret_cast<const uint8*>(Data.data()), int32(Data.size()));
    if (!FFileHelper::SaveArrayToFile(Bytes, *Temp) || Read(Temp, 16384) != Data)
        return false;
    return Files.Move(*File, *Temp, true, false, false, true);
}
#if !UE_BUILD_SHIPPING
struct FViewpoint {
    const TCHAR* Name;
    pr::Vec Eye, Target;
    float Lens;
    int32 Robot = 0;
};
constexpr FViewpoint Review[] = {
    {TEXT("welcome"), {}, {}, 0},
    {TEXT("navigation"), {}, {}, -1},
    {TEXT("layout"), {}, {}, -2},
    {TEXT("operation"), {}, {}, -3},
    {TEXT("workstation"), {1.21f, -1.18f, .502f}, {-.07f, .269f, .247f}, 36, 0},
    {TEXT("galbot"), {1.584f, -1.221f, .503f}, {.015f, .387f, .223f}, 32, 1},
    {TEXT("visor"), {.199f, -.114f, .535f}, {0, .507f, .429f}, 61, 2},
    {TEXT("unitree"), {1.18f, -.851f, .561f}, {0, .429f, .202f}, 36, 2},
    {TEXT("salon"), {2.16f, -1.391f, .629f}, {5.84f, 2.847f, .147f}, 21.5f},
    {TEXT("seat"), {5.977f, .463f, .296f}, {7.24f, 2.665f, -.109f}, 28},
    {TEXT("coffee"), {7.55f, 1.032f, .17f}, {6.945f, 2.128f, -.361f}, 47},
    {TEXT("rangefinder"), {7.327f, 1.807f, -.192f}, {7.437f, 2.222f, -.419f}, 62},
    {TEXT("grain"), {.47f, -.515f, .183f}, {.285f, -.059f, .033f}, 66},
    {TEXT("reading"), {3.062f, .379f, .219f}, {4.162f, 1.656f, -.17f}, 32},
    {TEXT("binding"), {5.995f, .626f, .471f}, {5.327f, 1.66f, -.291f}, 40},
    {TEXT("petals"), {7.923f, 1.019f, .237f}, {8.796f, 2.069f, -.106f}, 36},
    {TEXT("clock"), {14.005f, 2.983f, .022f}, {13.638f, 3.36f, -.171f}, 48},
    {TEXT("touch"), {.197f, -.621f, .253f}, {.024f, -.064f, .036f}, 40},
    {TEXT("kitchen"), {1.624f, 1.289f, .734f}, {-1.852f, .066f, .14f}, 19},
    {TEXT("primary"), {13.302f, -1.249f, .791f}, {15.036f, 2.44f, .041f}, 20},
    {TEXT("weft"), {5.318f, 1.552f, .138f}, {5.62f, 2.924f, -.029f}, 44},
    {TEXT("shelf"), {6.694f, -5.581f, .369f}, {7.85f, -5.021f, .438f}, 41},
    {TEXT("keys"), {6.725f, -5.819f, .372f}, {6.865f, -6.206f, -.04f}, 44},
    {TEXT("study"), {5.083f, -3.849f, .732f}, {6.66f, -6.426f, .114f}, 18},
    {TEXT("dining"), {2.209f, 1.03f, .642f}, {-.6f, 2.598f, .156f}, 20},
    {TEXT("entry"), {2.216f, -3.778f, .69f}, {2.634f, -6.639f, .071f}, 19},
    {TEXT("laundry"), {.219f, -4.376f, .761f}, {-.871f, -6.61f, .032f}, 19},
    {TEXT("guest"), {13.581f, -4.028f, .718f}, {15.149f, -6.456f, .101f}, 19},
    {TEXT("fold"), {14.129f, -4.517f, .428f}, {14.805f, -5.292f, -.115f}, 35},
    {TEXT("play"), {8.945f, -3.876f, .62f}, {10.635f, -6.118f, -.081f}, 19},
    {TEXT("bath"), {10.632f, -1.686f, .7f}, {11.343f, .905f, .356f}, 19},
};
#endif
} // namespace
struct FRobotStage {
    pr::Standalone Local;
    pr::Interactor Op;
    robotview::FBenchView View;
    bool bLive = false, bWarned = false, bHadFocus = false;
    bool bPinch[2]{};
    double FirstFrame = 0, LastStats = 0;
#if PLATFORM_ANDROID
    double CheckAccessAt = 0;
#endif
    int32 Frames = 0, HeadSamples = 0, ControllerSamples = 0, HandSamples = 0;
    float Pitch = -.16f, Yaw = 0;
#if PLATFORM_MAC && !WITH_EDITOR
    FPreviewPointer WindowPointer;
#endif
#if !UE_BUILD_SHIPPING
    bool bSmoke = FParse::Param(FCommandLine::Get(), TEXT("PicoSmoke"));
    bool bUsb = FParse::Param(FCommandLine::Get(), TEXT("PicoUSB"));
    bool bViewsOnly = FParse::Param(FCommandLine::Get(), TEXT("PicoViews"));
    bool bGallery = bViewsOnly || FParse::Param(FCommandLine::Get(), TEXT("PicoGallery"));
    bool bStarted = false, bLift = false, bShot = false;
    int32 Tested = 0, Index = -1, Wait = 0;
    TArray<FString> ReviewNames;
    int32 NextView(int32 After) const {
        for (int32 I = After + 1; I < int32(UE_ARRAY_COUNT(Review)); ++I)
            if (ReviewNames.IsEmpty() || ReviewNames.Contains(FString(Review[I].Name)))
                return I;
        return int32(UE_ARRAY_COUNT(Review));
    }
    float MaxHeight = 0;
    double ShotTime = 0;
#if WITH_EDITOR
    TUniquePtr<robotview::FCloudTour> Tour;
    int32 Settled = 0;
    double PendingSince = -1;
#endif
#endif
};
ARobotPawn::ARobotPawn() {
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.TickGroup = TG_PostUpdateWork;
    auto* Base = CreateDefaultSubobject<USceneComponent>(TEXT("TrackingOrigin"));
    SetRootComponent(Base);
    Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Head"));
    Camera->SetupAttachment(Base);
    Camera->bLockToHmd = true;
    Camera->SetFieldOfView(88);
    // Match the headset's LDR output. The surface shader already rolls off highlights.
    auto& Tone = Camera->PostProcessSettings;
    Tone.bOverride_AutoExposureBias = true;
    Tone.AutoExposureBias = 0;
    Tone.bOverride_ToneCurveAmount = true;
    Tone.ToneCurveAmount = 0;
    Tone.bOverride_ExpandGamut = true;
    Tone.ExpandGamut = 0;
    Tone.bOverride_VignetteIntensity = true;
    Tone.VignetteIntensity = 0;
    Anchor = CreateDefaultSubobject<USceneComponent>(TEXT("SceneOrigin"));
    Anchor->SetupAttachment(Base);
    for (auto Name : {TEXT("LeftAim"), TEXT("LeftGrip"), TEXT("RightAim"), TEXT("RightGrip")}) {
        auto* Wand = CreateDefaultSubobject<UMotionControllerComponent>(FName(Name));
        Wand->SetupAttachment(Base);
        Wand->SetTrackingMotionSource(FName(Name));
        Wands.Add(Wand);
    }
}
void ARobotPawn::SetupPlayerInputComponent(UInputComponent* Input) {
    Super::SetupPlayerInputComponent(Input);
    Actions.Reset();
    if (auto* EI = Cast<UEnhancedInputComponent>(Input)) {
        for (auto Name : {TEXT("IA_LeftTrigger"), TEXT("IA_LeftGrip"), TEXT("IA_RightTrigger"),
                          TEXT("IA_RightGrip")}) {
            auto Path = FString::Printf(TEXT("/Game/RobotMaterials/%s.%s"), Name, Name);
            auto* A = LoadObject<UInputAction>(nullptr, *Path);
            Actions.Add(A);
            if (A)
                EI->BindActionValue(A);
        }
    }
}
void ARobotPawn::BeginPlay() {
    Super::BeginPlay();
    Stage = MakeShared<FRobotStage>();
    auto& S = *Stage;
    S.FirstFrame = S.LastStats = FPlatformTime::Seconds();
    FCoreDelegates::ApplicationWillEnterBackgroundDelegate.AddUObject(this, &ARobotPawn::Suspend);
    FCoreDelegates::ApplicationWillDeactivateDelegate.AddUObject(this, &ARobotPawn::Suspend);
    S.Local.source = [](const pr::Robot& R, const pr::World& W) {
        FString Robot = UTF8_TO_TCHAR(R.id.data()), Scene = UTF8_TO_TCHAR(W.id.data());
        return Read(FPaths::ProjectContentDir() / TEXT("Models") /
                        (Robot + TEXT("_") + Scene + TEXT(".xml")),
                    8 * 1024 * 1024);
    };
    bool bUseSaved = true;
#if !UE_BUILD_SHIPPING
    bUseSaved = !S.bSmoke && !S.bGallery;
#if WITH_EDITOR
    const TCHAR* Args = FCommandLine::Get();
    if (FParse::Param(Args, TEXT("PicoTour")) && FParse::Param(Args, TEXT("NoHMD")) &&
        FParse::Param(Args, TEXT("RenderOffscreen")) && S.bGallery && !S.bViewsOnly && !S.bSmoke &&
        !S.bUsb)
        S.Tour = MakeUnique<robotview::FCloudTour>();
#endif
#endif
    S.bLive = S.View.Open(Anchor) && S.Op.cell.begin(
                                         S.Local, S.FirstFrame,
                                         [bUseSaved](const pr::World& World) {
                                             return bUseSaved ? ReadLayout(World) : std::string{};
                                         },
                                         SaveLayout);
    if (!S.bLive) {
        UE_LOG(LogTemp, Error,
               TEXT("PicoRobot startup failed: check cooked materials, interface and physics "
                    "models. %s"),
               UTF8_TO_TCHAR(S.Local.error.c_str()));
        return;
    }
#if !PLATFORM_ANDROID
    if (auto* PC = Cast<APlayerController>(Controller)) {
        PC->bShowMouseCursor = true;
        FInputModeGameAndUI Mode;
        Mode.SetHideCursorDuringCapture(false);
        PC->SetInputMode(Mode);
    }
#endif
    UE_LOG(LogTemp, Display,
           TEXT("PicoRobot stage ready. %d robot packs, %d scenes, %d input actions"),
           pr::robotCount, pr::worldCount, Actions.Num());
}
void ARobotPawn::Suspend() {
    if (!Stage)
        return;
    Stage->Op.cell.suspend();
    Stage->Op.resetHands();
    Stage->bPinch[0] = Stage->bPinch[1] = false;
    Stage->bHadFocus = false;
#if PLATFORM_MAC && !WITH_EDITOR
    Stage->WindowPointer.Reset();
#endif
#if PLATFORM_ANDROID
    Stage->CheckAccessAt = 0;
#endif
    PicoBodyInput(false);
}
void ARobotPawn::EndPlay(const EEndPlayReason::Type Reason) {
    FCoreDelegates::ApplicationWillEnterBackgroundDelegate.RemoveAll(this);
    FCoreDelegates::ApplicationWillDeactivateDelegate.RemoveAll(this);
    Suspend();
    Stage.Reset();
    Super::EndPlay(Reason);
}
void ARobotPawn::Tick(float Dt) {
    Super::Tick(Dt);
    if (!Stage || !Stage->bLive)
        return;
    auto& S = *Stage;
    auto& Op = S.Op;
    auto& Cell = Op.cell;
    double Now = FPlatformTime::Seconds();
    pr::Observation Input;
    auto XR = GEngine->XRSystem;
    bool UseHMD = XR.IsValid() && XR->IsHeadTrackingAllowedForWorld(*GetWorld());
#if WITH_EDITOR && !UE_BUILD_SHIPPING
    if (!UseHMD && S.Tour) {
        S.Tour->Tick(S.View, Op, Camera, Now);
        return;
    }
#endif
    if (UseHMD) {
#if PLATFORM_ANDROID
        S.bWarned = false;
        if (Now >= S.CheckAccessAt) {
            if (S.CheckAccessAt == 0)
                Op.menu.handAccess = 2;
            S.CheckAccessAt = Now + (Op.menu.handAccess == 2 ? .1 : 1.);
            if (JNIEnv* Env = FAndroidApplication::GetJavaEnv()) {
                static jmethodID Query =
                    FJavaWrapper::FindMethod(Env, FJavaWrapper::GameActivityClassID,
                                             "AndroidThunkJava_PicoHandAccess", "()I", true);
                if (Query) {
                    int Access = Env->CallIntMethod(FJavaWrapper::GameActivityThis, Query);
                    if (Access != Op.menu.handAccess)
                        UE_LOG(LogTemp, Display, TEXT("PicoRobot hand permission=%d"), Access);
                    Op.menu.handAccess = Access;
                }
            }
        }
#endif
        FQuat Q = FQuat::Identity;
        FVector P = FVector::ZeroVector;
        auto Space = XR->GetTrackingOrigin();
        Input.floorRelative =
            Space == EHMDTrackingOrigin::Stage || Space == EHMDTrackingOrigin::LocalFloor;
        Input.valid = XR->GetCurrentPose(IXRTrackingSystem::HMDDeviceId, Q, P);
        Input.tracked = Input.valid && XR->IsTracking(IXRTrackingSystem::HMDDeviceId);
        Input.head = robotview::PoseOf(P, Q);
        if (Input.tracked)
            ++S.HeadSamples;
        auto* Enhanced = Cast<UEnhancedInputComponent>(InputComponent);
        auto& Features = IModularFeatures::Get();
        // Even valid-looking cached keypoints must not trigger a gesture while permission is
        // pending or denied. Motion controllers have their own tracking path.
        TArray<IHandTracker*> Trackers;
        if (Op.menu.acceptsHands())
            Trackers = Features.GetModularFeatureImplementations<IHandTracker>(
                IHandTracker::GetModularFeatureName());
        for (int I = 0; I < 2; ++I) {
            auto& D = Input.device[I];
            const auto* Aim = Wands[2 * I].Get();
            const auto* Grip = Wands[2 * I + 1].Get();
            D.aimValid = Aim->IsTracked();
            D.gripValid = Grip->IsTracked();
            D.aim = robotview::PoseOf(Aim->GetRelativeLocation(),
                                      Aim->GetRelativeRotation().Quaternion());
            D.grip = robotview::Metres(Grip->GetRelativeLocation());
            auto Value = [&](int Index) {
                return Enhanced && Actions.IsValidIndex(Index) && Actions[Index]
                           ? Enhanced->GetBoundActionValue(Actions[Index]).Get<float>()
                           : 0.f;
            };
            D.trigger = Value(I * 2);
            D.squeeze = Value(I * 2 + 1);
            if (D.aimValid)
                ++S.ControllerSamples;
            for (auto* Tracker : Trackers) {
                auto Which = I ? EControllerHand::Right : EControllerHand::Left;
                TArray<FVector> Poses;
                TArray<FQuat> Rotations;
                TArray<float> Radii;
                bool bTracked = false;
                if (!Tracker->IsHandTrackingStateValid() ||
                    !Tracker->GetAllKeypointStates(Which, Poses, Rotations, Radii, bTracked) ||
                    !bTracked || Poses.Num() < pr::HandJoints::Count || Rotations.IsEmpty())
                    continue;
                using Joints = pr::HandJoints;
                static_assert(int(EHandKeypoint::Palm) == Joints::Palm &&
                              int(EHandKeypoint::Wrist) == Joints::Wrist &&
                              int(EHandKeypoint::ThumbTip) == Joints::ThumbTip &&
                              int(EHandKeypoint::IndexTip) == Joints::IndexTip &&
                              int(EHandKeypoint::IndexProximal) == Joints::IndexBase &&
                              int(EHandKeypoint::LittleProximal) == Joints::LittleBase &&
                              int(EHandKeypoint::LittleTip) + 1 == Joints::Count);
                const auto Base = GetActorTransform();
                Joints Frame;
                for (int J = 0; J < Joints::Count; ++J) {
                    if (!Poses[J].ContainsNaN())
                        Frame.set(J, robotview::Metres(Base.InverseTransformPosition(Poses[J])));
                }
                if (Rotations[Joints::Palm].ContainsNaN() ||
                    !Rotations[Joints::Palm].IsNormalized())
                    Frame.orientation = {0, 0, 0, 0};
                else
                    Frame.orientation =
                        robotview::PoseOf(FVector::ZeroVector,
                                          Base.InverseTransformRotation(Rotations[Joints::Palm]))
                            .r;
                if (!pr::sampleHand(D, Frame, I, S.bPinch[I]))
                    continue;
                S.bPinch[I] = D.pinch;
                ++S.HandSamples;
                break;
            }
            if (!D.fingers)
                S.bPinch[I] = false;
        }
        auto Body = PicoBodyInput(Op.menu.body);
        Input.body.mask = Body.Mask;
        for (int I = 0; I < 3; ++I)
            if (Body.Mask & (1u << I)) {
                auto Transform = Body.Joints[I];
                Input.body.poses[I] =
                    robotview::PoseOf(Transform.GetLocation(), Transform.GetRotation());
            }
    } else {
#if !PLATFORM_ANDROID
        Input.valid = Input.tracked = true;
        if (auto* PC = Cast<APlayerController>(Controller)) {
            auto Key = [&](const FKey& K) { return PC->WasInputKeyJustPressed(K); };
            auto Held = [&](const FKey& K) { return PC->IsInputKeyDown(K) ? 1.f : 0.f; };
            auto Send = [&](pr::Action Act, int Arg = 0) { Op.action({Act, Arg}, Now); };
            pr::Vec Move{Held(EKeys::D) - Held(EKeys::A), Held(EKeys::W) - Held(EKeys::S),
                         Held(EKeys::E) - Held(EKeys::Q)};
            if (!Held(EKeys::LeftMouseButton) && !Held(EKeys::RightMouseButton))
                Op.movePreview(Move, Dt * (Held(EKeys::LeftShift) ? .28f : 1.f));
            S.Yaw += (Held(EKeys::Left) - Held(EKeys::Right)) * Dt;
            S.Pitch =
                FMath::Clamp(S.Pitch + (Held(EKeys::Up) - Held(EKeys::Down)) * Dt, -1.1f, .9f);
            if (Key(EKeys::SpaceBar))
                Send(pr::Action::Play);
            if (Key(EKeys::C))
                Send(pr::Action::Center);
            if (Key(EKeys::Tab)) {
                Op.menu.show(Cell.editor.editing ? pr::Page::Edit : pr::Page::Dock);
                Op.anchorMenu();
            }
            if (Key(EKeys::G))
                Send(pr::Action::Grip, -1);
            if (Key(EKeys::R))
                Send(pr::Action::Reset);
            if (Key(EKeys::Period))
                Send(pr::Action::Single);
            if (Key(EKeys::One))
                Send(pr::Action::Robot, 0);
            if (Key(EKeys::Two))
                Send(pr::Action::Robot, 1);
            if (Key(EKeys::Three))
                Send(pr::Action::Robot, 2);
            if (Key(EKeys::M))
                Send(pr::Action::Hide);
            FVector Position, Direction;
            bool Click = Held(EKeys::LeftMouseButton) > 0;
#if PLATFORM_MAC && !WITH_EDITOR
            const bool Local = S.WindowPointer.Read(*PC, Position, Direction, Click);
            // Apply a click at its actual position, without interpolation from
            // the previous controller ray when the pointer has just moved.
            if (Local && Click && !Op.before[1])
                Op.rig[1].valid = false;
#else
            constexpr bool Local = false;
#endif
            if (Local || PC->DeprojectMousePositionToWorld(Position, Direction)) {
                auto& D = Input.device[1];
                D.aimValid = true;
                D.aim = robotview::PoseOf(GetActorTransform().InverseTransformPosition(Position),
                                          GetActorTransform()
                                              .InverseTransformVectorNoScale(Direction)
                                              .Rotation()
                                              .Quaternion());
                D.trigger = Click ? 1.f : 0.f;
                D.squeeze = Held(EKeys::RightMouseButton);
            }
        }
        Input.head.r = pr::Quat::axis(pr::up, S.Yaw) * pr::Quat::axis(pr::right, S.Pitch);
        Camera->SetRelativeRotation(robotview::Attitude(Input.head.r));
#else
        // A developer must explicitly select both a review mode and a non-XR session.
        // No simulated pose is available in the distributable build.
        bool bReview = false;
#if !UE_BUILD_SHIPPING
        bReview = (S.bSmoke || S.bGallery) && FParse::Param(FCommandLine::Get(), TEXT("NoHMD"));
#endif
        if (!bReview) {
            // A runtime can drop the session before broadcasting the focus event.
            // Stop the companion and release any captured gesture on that frame.
            if (S.bHadFocus)
                Suspend();
            if (!S.bWarned) {
                UE_LOG(LogTemp, Warning, TEXT("PicoRobot waiting for immersive OpenXR session"));
                S.bWarned = true;
            }
            return;
        }
        Input.valid = Input.tracked = true;
        Input.head.r = pr::Quat::axis(pr::right, S.Pitch);
        Camera->SetRelativeRotation(robotview::Attitude(Input.head.r));
#endif
    }
    bool Focus = !UseHMD || !FApp::UseVRFocus() || FApp::HasVRFocus();
    if (!Focus && S.bHadFocus)
        Suspend();
    S.bHadFocus = Focus;
#if !UE_BUILD_SHIPPING
    if (!UseHMD && (S.bSmoke || S.bGallery))
        Input.device[1] = {};
    if (!S.bStarted && Focus && Input.tracked) {
        S.bStarted = true;
        S.FirstFrame = Now;
        if (S.bGallery && !UseHMD) {
            FString Requested;
            if (FParse::Value(FCommandLine::Get(), TEXT("PicoFrames="), Requested))
                Requested.ParseIntoArray(S.ReviewNames, TEXT("+"), true);
            for (const auto& Name : S.ReviewNames) {
                bool bFound = false;
                for (const auto& View : Review)
                    bFound |= Name.Equals(View.Name, ESearchCase::CaseSensitive);
                if (!bFound) {
                    UE_LOG(LogTemp, Error, TEXT("PICO_ROBOT_VIEW unknown camera %s"), *Name);
                    FPlatformMisc::RequestExitWithStatus(false, 6);
                    return;
                }
            }
            if (S.bViewsOnly)
                S.Index = S.NextView(-1);
        }
        if (S.bUsb)
            Cell.chooseHost(true);
        if (S.bSmoke || S.bGallery)
            Op.menu.show(pr::Page::Hidden);
    }
#endif
    Op.update(Input, Focus, Dt, Now);
    if (!Op.centered) {
#if !UE_BUILD_SHIPPING
        // A runtime may return a valid pose before both tracking flags and
        // focus are ready. Report readiness without logging any coordinates.
        if (UseHMD && Now - S.LastStats >= 5) {
            UE_LOG(LogTemp, Display,
                   TEXT("PicoRobot awaiting first pose focus=%d valid=%d tracked=%d usable=%d"),
                   int(Focus), int(Input.valid), int(Input.tracked), int(Input.head.valid()));
            S.LastStats = Now;
        }
#endif
        return;
    }
    pr::Vec ViewPosition = Op.head.p;
#if !UE_BUILD_SHIPPING
    if (S.bGallery && !UseHMD && S.Index >= 0 && S.Index < int32(UE_ARRAY_COUNT(Review))) {
        const auto& View = Review[S.Index];
        if (S.Wait == 0) {
            if (Cell.editor.editing)
                Cell.finishEdit(false);
            if (Cell.model != View.Robot)
                Cell.selectRobot(View.Robot);
            // Exercise the same preview path used by the edit menu without writing a layout.
            if (FParse::Param(FCommandLine::Get(), TEXT("PicoWithoutDecorations")) && Cell.edit()) {
                for (int I = 0; I < Cell.world().count; ++I)
                    if (Cell.world().items[I].decoration.exists() &&
                        Cell.editor.pick(Cell.world(), I))
                        Cell.editor.toggleDecoration(Cell.world());
            } else if (View.Lens == -2 && Cell.edit())
                Cell.editor.pick(Cell.world(), Cell.world().find("forest_mug"));
        }
        if (View.Lens <= 0) {
            Op.menu.show(View.Lens == 0    ? pr::Page::Dock
                         : View.Lens == -2 ? pr::Page::Edit
                         : View.Lens == -3 ? pr::Page::Control
                                           : pr::Page::Places);
            Op.center(Input.head, Now);
            ViewPosition = Op.head.p;
            Camera->SetRelativeLocationAndRotation(FVector::ZeroVector,
                                                   robotview::Attitude(Input.head.r));
            Camera->SetFieldOfView(88);
        } else {
            Op.menu.show(pr::Page::Hidden);
            FRotator Rot = robotview::Direction(View.Target - View.Eye).Rotation();
            Op.origin = {};
            ViewPosition = View.Eye;
            Camera->SetRelativeLocation(robotview::Cm(View.Eye));
            Camera->SetRelativeRotation(Rot);
            Camera->SetFieldOfView(FMath::RadiansToDegrees(2 * FMath::Atan(18.f / View.Lens)));
        }
    }
#endif
    S.bLive = S.View.Render(Op, Now, ViewPosition);
    if (!S.bLive) {
        UE_LOG(LogTemp, Error, TEXT("PicoRobot scene binding failed"));
#if !UE_BUILD_SHIPPING
        if (S.bSmoke || S.bGallery)
            FPlatformMisc::RequestExitWithStatus(false, 6);
#endif
        return;
    }
    ++S.Frames;
    if (Now - S.LastStats >= 5) {
        UE_LOG(LogTemp, Display,
               TEXT("PicoRobot XR=%d focus=%d ticks=%d head=%d controllers=%d hands=%d time=%.3f "
                    "ready=%d stopped=%d"),
               int(UseHMD), int(Focus), S.Frames, S.HeadSamples, S.ControllerSamples, S.HandSamples,
               Cell.state.time(), int(Cell.available()), int(Cell.paused));
        S.Frames = S.HeadSamples = S.ControllerSamples = S.HandSamples = 0;
        S.LastStats = Now;
    }

#if !UE_BUILD_SHIPPING
    if (!(S.bSmoke || S.bGallery) || !Focus || !S.bStarted)
        return;
#if WITH_EDITOR
    // Mobile preview queues shader permutations on the first draw, after
    // the loading barrier. Let those requests finish while frames continue.
    // Do not block the game thread or compile unrelated engine materials.
    if (S.bGallery && !UseHMD && !S.bShot && (!S.bLift || S.Index >= 0)) {
        const bool bCompiling = S.View.MaterialsCompiling();
        if (bCompiling) {
            S.Settled = 0;
            if (S.PendingSince < 0)
                S.PendingSince = Now;
            if (Now - S.PendingSince > 120) {
                UE_LOG(LogTemp, Error, TEXT("PICO_ROBOT_MATERIALS timeout"));
                FPlatformMisc::RequestExitWithStatus(false, 7);
                return;
            }
        }
        // Allow the render thread and temporal history to catch up. Keep
        // the camera configured without repeating the layout edit command.
        if (S.Settled < 12) {
            if (S.Index >= 0)
                S.Wait = 1;
            if (!bCompiling)
                ++S.Settled;
            return;
        }
        if (S.PendingSince >= 0) {
            UE_LOG(LogTemp, Display, TEXT("PICO_ROBOT_MATERIALS ready after %.2f s"),
                   Now - S.PendingSince);
            S.PendingSince = -1;
        }
    }
#endif
    auto Frame = [&](const TCHAR* Title) {
        if (!S.bShot) {
            auto Path = FPaths::ScreenShotDir() / FString::Printf(TEXT("pico-%s.png"), Title);
            FScreenshotRequest::RequestScreenshot(Path, false, false, false, FIntRect(), true);
            UE_LOG(LogTemp, Display, TEXT("PICO_ROBOT_VIEW %s"), *Path);
            S.bShot = true;
            S.ShotTime = Now;
            return false;
        }
        return Now - S.ShotTime > .16 &&
               (!FScreenshotRequest::IsScreenshotRequested() || Now - S.ShotTime > 5);
    };
    if (S.Index >= 0) {
        const int32 ReadyFrames = PLATFORM_ANDROID ? 5 : 14;
        if (++S.Wait > ReadyFrames && Frame(Review[S.Index].Name)) {
            S.Wait = 0;
            S.bShot = false;
            S.Index = S.NextView(S.Index);
            if (S.Index >= int32(UE_ARRAY_COUNT(Review))) {
                S.bGallery = S.bSmoke = false;
                FPlatformMisc::RequestExitWithStatus(false, 0);
            }
        }
        return;
    }
    if (Cell.available() && !S.bLift) {
        S.bLift = Cell.algorithm(pr::Mode::Lift) && Cell.run(true);
        if (!S.bLift) {
            UE_LOG(LogTemp, Error, TEXT("PICO_ROBOT_SMOKE no example policy"));
            FPlatformMisc::RequestExitWithStatus(false, 5);
            return;
        }
    }
    if (S.bLift) {
        if (!Cell.host && !S.bGallery)
            for (int I = 0; I < 4 && !Cell.paused; ++I)
                Cell.update(Now, .05f);
        float Height =
            Cell.state.objects[Cell.lift.item].pose.p.z - Cell.saved()[Cell.lift.item].pose.p.z;
        S.MaxHeight = FMath::Max(S.MaxHeight, Height);
        if (S.bGallery && Cell.state.time() > 4.83f && !S.bShot) {
            FString Name = UTF8_TO_TCHAR(Cell.robot().id.data());
            Frame(*Name);
        }
    }
    if ((S.bLift && Cell.paused) || Cell.fault || Now - S.FirstFrame > 175 ||
        Cell.link.phase == pr::Connection::Phase::Lost ||
        Cell.link.phase == pr::Connection::Phase::Rejected ||
        Cell.link.phase == pr::Connection::Phase::Mismatch) {
        bool Passed = S.MaxHeight > .107f && !Cell.fault && Cell.state.time() > 8.8f &&
                      (!Cell.host || Cell.link.newton);
        UE_LOG(
            LogTemp, Display,
            TEXT("PICO_ROBOT_SMOKE robot=%s pass=%d lift_mm=%.2f steps=%d newton=%d endpoint=%d"),
            UTF8_TO_TCHAR(Cell.robot().id.data()), int(Passed), S.MaxHeight * 1000,
            int(Cell.state.step), int(Cell.link.newton), int(Cell.link.phase));
        if (!Passed || ++S.Tested >= pr::robotCount) {
            if (Passed && S.bGallery && !UseHMD) {
                Cell.chooseHost(false);
                Cell.selectRobot(0);
                S.Index = S.NextView(-1);
                S.bShot = false;
            } else {
                S.bSmoke = S.bGallery = false;
                FPlatformMisc::RequestExitWithStatus(false, Passed ? 0 : 5);
            }
        } else {
            Cell.selectRobot(S.Tested);
            S.MaxHeight = 0;
            S.FirstFrame = Now;
            S.bShot = false;
            S.bLift = false;
        }
    }
#endif
}
