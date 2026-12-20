#pragma once
#include "android.hpp"
#include <array>
#include <cstring>
#include <openxr/openxr.h>
#include <openxr/openxr_platform.h>

namespace headset {
inline void xrCheck(XrResult result, const char* what) {
    if (XR_FAILED(result))
        throw std::runtime_error(std::string(what) + " failed " + std::to_string(result));
}
#define XR_CALL(expr) ::headset::xrCheck((expr), #expr)
template <class T> T function(XrInstance instance, const char* id) {
    PFN_xrVoidFunction p{};
    XR_CALL(xrGetInstanceProcAddr(instance, id, &p));
    if (!p)
        throw std::runtime_error(std::string("Missing ") + id);
    return reinterpret_cast<T>(p);
}
constexpr XrPosef identity{{0, 0, 0, 1}, {0, 0, 0}};
inline Vec fromXR(XrVector3f v) {
    return {v.x, -v.z, v.y};
}
inline Pose fromXR(XrPosef p) {
    return {fromXR(p.position),
            {p.orientation.x, -p.orientation.z, p.orientation.y, p.orientation.w}};
}
inline bool usable(XrSpaceLocationFlags flags) {
    constexpr auto required =
        XR_SPACE_LOCATION_POSITION_VALID_BIT | XR_SPACE_LOCATION_ORIENTATION_VALID_BIT;
    return (flags & required) == required;
}
inline bool tracked(XrSpaceLocationFlags flags) {
    constexpr auto required =
        XR_SPACE_LOCATION_POSITION_TRACKED_BIT | XR_SPACE_LOCATION_ORIENTATION_TRACKED_BIT;
    return usable(flags) && (flags & required) == required;
}
struct Location {
    XrPosef pose = identity;
    XrSpaceLocationFlags flags{};
    XrSpaceVelocity velocity{XR_TYPE_SPACE_VELOCITY};
    void locate(XrSpace space, XrSpace base, XrTime time) {
        XrSpaceLocation sample{XR_TYPE_SPACE_LOCATION, &velocity};
        if (XR_SUCCEEDED(xrLocateSpace(space, base, time, &sample))) {
            flags = sample.locationFlags;
            if (usable(flags))
                pose = sample.pose;
        }
    }
};
struct Device {
    Location aim, grip;
    float trigger{}, squeeze{}, sx{}, sy{};
    XrTime triggerTime{}, squeezeTime{};
    bool primary{}, secondary{}, triggerActive{}, squeezeActive{};
    bool handActive{};
    XrHandJointLocationEXT joints[XR_HAND_JOINT_COUNT_EXT]{};
    bool pinch = false;
    bool handPose() const {
        return handActive && tracked(joints[XR_HAND_JOINT_PALM_EXT].locationFlags) &&
               tracked(joints[XR_HAND_JOINT_INDEX_TIP_EXT].locationFlags) &&
               tracked(joints[XR_HAND_JOINT_THUMB_TIP_EXT].locationFlags);
    }
    Vec handPosition() const {
        return (fromXR(joints[XR_HAND_JOINT_INDEX_TIP_EXT].pose.position) +
                fromXR(joints[XR_HAND_JOINT_THUMB_TIP_EXT].pose.position)) *
               .5f;
    }
};
struct Observations {
    Device device[2];
    XrTime predicted{};
    Location head;
    XrView eyes[2] = {{XR_TYPE_VIEW}, {XR_TYPE_VIEW}};
    XrViewStateFlags viewFlags{};
    uint64_t sampleNs{};
};

class Actions {
    XrInstance instance{};
    XrActionSet set{};
    XrPath hands[2]{};
    XrAction aim{}, grip{}, trigger{}, squeeze{}, stick{}, primary{}, secondary{};
    XrSpace aimSpace[2]{}, gripSpace[2]{};
    XrHandTrackerEXT trackers[2]{};
    PFN_xrLocateHandJointsEXT locateJoints{};
    PFN_xrDestroyHandTrackerEXT destroyTracker{};
    bool pinch[2]{};
    XrPath path(const char* p) const {
        XrPath s{};
        XR_CALL(xrStringToPath(instance, p, &s));
        return s;
    }
    void make(XrAction& action, const char* name, XrActionType type) {
        XrActionCreateInfo i{XR_TYPE_ACTION_CREATE_INFO};
        std::snprintf(i.actionName, sizeof(i.actionName), "%s", name);
        std::snprintf(i.localizedActionName, sizeof(i.localizedActionName), "%s", name);
        i.actionType = type;
        i.countSubactionPaths = 2;
        i.subactionPaths = hands;
        XR_CALL(xrCreateAction(set, &i, &action));
    }
    void profile(const char* profile, int style) {
        std::vector<XrActionSuggestedBinding> bindings;
        for (int j = 0; j < 2; ++j) {
            std::string user = j == 0 ? "/user/hand/left/input/" : "/user/hand/right/input/";
            auto map = [&](XrAction action, const char* component) {
                bindings.push_back({action, path((user + component).c_str())});
            };
            map(aim, "aim/pose");
            map(grip, "grip/pose");
            if (style == 1) {
                map(trigger, "trigger/value");
                map(squeeze, "squeeze/value");
                map(stick, "thumbstick");
                map(primary, j == 0 ? "x/click" : "a/click");
                map(secondary, j == 0 ? "y/click" : "b/click");
            } else if (style == 2)
                map(trigger, "pinch_ext/value");
            else
                map(trigger, "select/click");
        }
        XrInteractionProfileSuggestedBinding suggested{
            XR_TYPE_INTERACTION_PROFILE_SUGGESTED_BINDING};
        suggested.interactionProfile = path(profile);
        suggested.countSuggestedBindings = uint32_t(bindings.size());
        suggested.suggestedBindings = bindings.data();
        auto result = xrSuggestInteractionProfileBindings(instance, &suggested);
        PRLOG("Bindings %s = %d", profile, result);
    }

  public:
    void initialize(XrInstance api, XrSession session, bool standard, bool ultra, bool handActions,
                    bool jointsEnabled) {
        instance = api;
        hands[0] = path("/user/hand/left");
        hands[1] = path("/user/hand/right");
        XrActionSetCreateInfo info{XR_TYPE_ACTION_SET_CREATE_INFO};
        std::strcpy(info.actionSetName, "workcell");
        std::strcpy(info.localizedActionSetName, "Workcell");
        XR_CALL(xrCreateActionSet(instance, &info, &set));
        make(aim, "aim", XR_ACTION_TYPE_POSE_INPUT);
        make(grip, "grip", XR_ACTION_TYPE_POSE_INPUT);
        make(trigger, "trigger", XR_ACTION_TYPE_FLOAT_INPUT);
        make(squeeze, "clutch", XR_ACTION_TYPE_FLOAT_INPUT);
        make(primary, "primary", XR_ACTION_TYPE_BOOLEAN_INPUT);
        make(secondary, "secondary", XR_ACTION_TYPE_BOOLEAN_INPUT);
        make(stick, "stick", XR_ACTION_TYPE_VECTOR2F_INPUT);
        profile("/interaction_profiles/khr/simple_controller", 0);
        if (standard) {
            profile("/interaction_profiles/bytedance/pico_neo3_controller", 1);
            profile("/interaction_profiles/bytedance/pico4_controller", 1);
        }
        if (ultra)
            profile("/interaction_profiles/bytedance/pico_ultra_controller_bd", 1);
        if (handActions)
            profile("/interaction_profiles/ext/hand_interaction_ext", 2);
        XrSessionActionSetsAttachInfo attach{XR_TYPE_SESSION_ACTION_SETS_ATTACH_INFO};
        attach.countActionSets = 1;
        attach.actionSets = &set;
        XR_CALL(xrAttachSessionActionSets(session, &attach));
        if (jointsEnabled) {
            locateJoints = function<PFN_xrLocateHandJointsEXT>(api, "xrLocateHandJointsEXT");
            destroyTracker = function<PFN_xrDestroyHandTrackerEXT>(api, "xrDestroyHandTrackerEXT");
        }
        for (int i = 0; i < 2; ++i) {
            XrActionSpaceCreateInfo si{XR_TYPE_ACTION_SPACE_CREATE_INFO};
            si.subactionPath = hands[i];
            si.poseInActionSpace = identity;
            si.action = aim;
            XR_CALL(xrCreateActionSpace(session, &si, &aimSpace[i]));
            si.action = grip;
            XR_CALL(xrCreateActionSpace(session, &si, &gripSpace[i]));
            if (jointsEnabled) {
                XrHandTrackerCreateInfoEXT hi{XR_TYPE_HAND_TRACKER_CREATE_INFO_EXT};
                hi.hand = i == 0 ? XR_HAND_LEFT_EXT : XR_HAND_RIGHT_EXT;
                hi.handJointSet = XR_HAND_JOINT_SET_DEFAULT_EXT;
                auto create = function<PFN_xrCreateHandTrackerEXT>(api, "xrCreateHandTrackerEXT");
                auto result = create(session, &hi, &trackers[i]);
                PRLOG("Hand tracker %d = %d", i, result);
                if (XR_FAILED(result))
                    trackers[i] = XR_NULL_HANDLE;
            }
        }
    }
    void profiles(XrSession session) {
        for (int i = 0; i < 2; ++i) {
            XrInteractionProfileState st{XR_TYPE_INTERACTION_PROFILE_STATE};
            if (XR_FAILED(xrGetCurrentInteractionProfile(session, hands[i], &st)) ||
                st.interactionProfile == XR_NULL_PATH)
                continue;
            char label[XR_MAX_PATH_LENGTH]{};
            uint32_t n{};
            if (XR_SUCCEEDED(
                    xrPathToString(instance, st.interactionProfile, sizeof(label), &n, label)))
                PRLOG("Profile %d %s", i, label);
        }
    }
    void poll(XrSession session, XrSpace local, Observations& obs) {
        XrActiveActionSet active{set, XR_NULL_PATH};
        XrActionsSyncInfo sync{XR_TYPE_ACTIONS_SYNC_INFO};
        sync.countActiveActionSets = 1;
        sync.activeActionSets = &active;
        if (xrSyncActions(session, &sync) != XR_SUCCESS)
            return;
        for (int i = 0; i < 2; ++i) {
            auto& d = obs.device[i];
            XrActionStateGetInfo q{XR_TYPE_ACTION_STATE_GET_INFO};
            q.subactionPath = hands[i];
            auto locate = [&](XrAction a, XrSpace space, Location& l) {
                q.action = a;
                XrActionStatePose st{XR_TYPE_ACTION_STATE_POSE};
                if (XR_SUCCEEDED(xrGetActionStatePose(session, &q, &st)) && st.isActive)
                    l.locate(space, local, obs.predicted);
            };
            locate(aim, aimSpace[i], d.aim);
            locate(grip, gripSpace[i], d.grip);
            auto amount = [&](XrAction a, float& value, XrTime& time, bool& enabled) {
                q.action = a;
                XrActionStateFloat st{XR_TYPE_ACTION_STATE_FLOAT};
                if (XR_SUCCEEDED(xrGetActionStateFloat(session, &q, &st)) && st.isActive) {
                    value = st.currentState;
                    time = st.lastChangeTime;
                    enabled = true;
                }
            };
            amount(trigger, d.trigger, d.triggerTime, d.triggerActive);
            amount(squeeze, d.squeeze, d.squeezeTime, d.squeezeActive);
            auto boolean = [&](XrAction a) {
                q.action = a;
                XrActionStateBoolean st{XR_TYPE_ACTION_STATE_BOOLEAN};
                return XR_SUCCEEDED(xrGetActionStateBoolean(session, &q, &st)) && st.isActive &&
                       st.currentState;
            };
            d.primary = boolean(primary);
            d.secondary = boolean(secondary);
            q.action = stick;
            XrActionStateVector2f st{XR_TYPE_ACTION_STATE_VECTOR2F};
            if (XR_SUCCEEDED(xrGetActionStateVector2f(session, &q, &st)) && st.isActive) {
                d.sx = st.currentState.x;
                d.sy = st.currentState.y;
            }
            if (trackers[i]) {
                XrHandJointsLocateInfoEXT hi{XR_TYPE_HAND_JOINTS_LOCATE_INFO_EXT};
                hi.baseSpace = local;
                hi.time = obs.predicted;
                XrHandJointLocationsEXT hl{XR_TYPE_HAND_JOINT_LOCATIONS_EXT};
                hl.jointCount = XR_HAND_JOINT_COUNT_EXT;
                hl.jointLocations = d.joints;
                d.handActive = XR_SUCCEEDED(locateJoints(trackers[i], &hi, &hl)) && hl.isActive;
                if (d.handPose()) {
                    float distance = (fromXR(d.joints[XR_HAND_JOINT_INDEX_TIP_EXT].pose.position) -
                                      fromXR(d.joints[XR_HAND_JOINT_THUMB_TIP_EXT].pose.position))
                                         .norm();
                    d.pinch = pinch[i] = distance < (pinch[i] ? .032f : .021f);
                } else
                    pinch[i] = false;
            }
        }
    }
    void release() {
        for (int i = 0; i < 2; ++i) {
            if (trackers[i])
                destroyTracker(trackers[i]);
            if (aimSpace[i])
                xrDestroySpace(aimSpace[i]);
            if (gripSpace[i])
                xrDestroySpace(gripSpace[i]);
        }
        if (set)
            xrDestroyActionSet(set);
    }
};
} // namespace headset
