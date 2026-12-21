#include "PicoBody.h"
#include "IOpenXRExtensionPlugin.h"
#include "IOpenXRHMDModule.h"
#include "Misc/ScopeLock.h"
#include "Modules/ModuleManager.h"
#include "OpenXRCore.h"

namespace {
FCriticalSection Gate;
FPicoBodyFrame Latest;
bool bRequested = false;
double Updated = 0;
} // namespace

FPicoBodyFrame PicoBodyInput(bool bEnable) {
    FScopeLock Lock(&Gate);
    bRequested = bEnable;
    if (!bEnable || FPlatformTime::Seconds() - Updated > .20)
        Latest = FPicoBodyFrame{};
    return Latest;
}

class FPicoBodyModule final : public IModuleInterface, public IOpenXRExtensionPlugin {
    PFN_xrCreateBodyTrackerBD Create = nullptr;
    PFN_xrDestroyBodyTrackerBD Destroy = nullptr;
    PFN_xrLocateBodyJointsBD Locate = nullptr;
    XrBodyTrackerBD Tracker = XR_NULL_HANDLE;
    bool bSupported = false;
    double RetryAt = 0;
    void Close() {
        if (Tracker && Destroy)
            Destroy(Tracker);
        Tracker = XR_NULL_HANDLE;
        RetryAt = 0;
        FScopeLock Lock(&Gate);
        Latest = FPicoBodyFrame{};
    }

  public:
    void StartupModule() override { RegisterOpenXRExtensionModularFeature(); }
    void ShutdownModule() override { UnregisterOpenXRExtensionModularFeature(); }
    FString GetDisplayName() override { return TEXT("PICO Robot Body"); }
    bool GetOptionalExtensions(TArray<const ANSICHAR*>& Out) override {
        Out.AddUnique(XR_BD_BODY_TRACKING_EXTENSION_NAME);
        return true;
    }
    void PostGetSystem(XrInstance Instance, XrSystemId System) override {
        bSupported = false;
        if (!IOpenXRHMDModule::Get().IsExtensionEnabled(TEXT("XR_BD_body_tracking")))
            return;
        XrSystemBodyTrackingPropertiesBD Properties{};
        Properties.type = XR_TYPE_SYSTEM_BODY_TRACKING_PROPERTIES_BD;
        XrSystemProperties SystemInfo{};
        SystemInfo.type = XR_TYPE_SYSTEM_PROPERTIES;
        SystemInfo.next = &Properties;
        if (XR_FAILED(xrGetSystemProperties(Instance, System, &SystemInfo)) ||
            !Properties.supportsBodyTracking)
            return;
        xrGetInstanceProcAddr(Instance, "xrCreateBodyTrackerBD", (PFN_xrVoidFunction*)&Create);
        xrGetInstanceProcAddr(Instance, "xrDestroyBodyTrackerBD", (PFN_xrVoidFunction*)&Destroy);
        xrGetInstanceProcAddr(Instance, "xrLocateBodyJointsBD", (PFN_xrVoidFunction*)&Locate);
        bSupported = Create && Destroy && Locate;
        UE_LOG(LogTemp, Display, TEXT("PicoRobot optional body tracking support=%d"),
               int(bSupported));
    }
    void OnDestroySession(XrSession Session) override { Close(); }
    void UpdateDeviceLocations(XrSession Session, XrTime Time, XrSpace Space) override {
        if (!bSupported)
            return;
        bool bEnabled;
        {
            FScopeLock Lock(&Gate);
            bEnabled = bRequested;
        }
        if (!bEnabled) {
            if (Tracker)
                Close();
            return;
        }
        double Now = FPlatformTime::Seconds();
        if (!Tracker) {
            if (RetryAt > Now)
                return;
            XrBodyTrackerCreateInfoBD Info{};
            Info.type = XR_TYPE_BODY_TRACKER_CREATE_INFO_BD;
            Info.jointSet = XR_BODY_JOINT_SET_BODY_WITHOUT_ARM_BD;
            if (XR_FAILED(Create(Session, &Info, &Tracker))) {
                Tracker = XR_NULL_HANDLE;
                RetryAt = Now + 3;
                return;
            }
        }
        XrBodyJointLocationBD Joints[XR_BODY_JOINT_WITHOUT_ARM_COUNT_BD]{};
        XrBodyJointLocationsBD Output{};
        Output.type = XR_TYPE_BODY_JOINT_LOCATIONS_BD;
        Output.jointLocationCount = UE_ARRAY_COUNT(Joints);
        Output.jointLocations = Joints;
        XrBodyJointsLocateInfoBD Query{};
        Query.type = XR_TYPE_BODY_JOINTS_LOCATE_INFO_BD;
        Query.baseSpace = Space;
        Query.time = Time;
        FPicoBodyFrame Frame;
        if (XR_SUCCEEDED(Locate(Tracker, &Query, &Output))) {
            constexpr int Index[] = {XR_BODY_JOINT_PELVIS_BD, XR_BODY_JOINT_LEFT_ANKLE_BD,
                                     XR_BODY_JOINT_RIGHT_ANKLE_BD};
            // A last known pose may remain valid after tracking is lost. Require
            // both tracked bits for each input independently, even if other
            // joints in this body set are missing.
            constexpr auto Valid =
                XR_SPACE_LOCATION_POSITION_VALID_BIT | XR_SPACE_LOCATION_ORIENTATION_VALID_BIT |
                XR_SPACE_LOCATION_POSITION_TRACKED_BIT | XR_SPACE_LOCATION_ORIENTATION_TRACKED_BIT;
            for (int I = 0; I < 3; ++I) {
                const auto& Joint = Joints[Index[I]];
                if ((Joint.locationFlags & Valid) != Valid)
                    continue;
                Frame.Joints[I] = ToFTransform(Joint.pose, 100.f);
                if (Frame.Joints[I].IsValid())
                    Frame.Mask |= 1u << I;
            }
        }
        FScopeLock Lock(&Gate);
        Latest = Frame;
        Updated = Now;
    }
};
IMPLEMENT_MODULE(FPicoBodyModule, PicoBody)
