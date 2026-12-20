#pragma once
#include "interaction.hpp"
#include "record.hpp"
#include <set>

namespace headset {
struct Swapchain {
    XrSwapchain chain{};
    int width{}, height{};
    GLuint fbo{}, depth{};
    bool gamma{};
    std::vector<XrSwapchainImageOpenGLESKHR> images;
    void open(XrSession s, XrViewConfigurationView v, int64_t format) {
        width = int(v.recommendedImageRectWidth);
        height = int(v.recommendedImageRectHeight);
        gamma = format != GL_SRGB8_ALPHA8;
        XrSwapchainCreateInfo config{XR_TYPE_SWAPCHAIN_CREATE_INFO};
        config.usageFlags =
            XR_SWAPCHAIN_USAGE_COLOR_ATTACHMENT_BIT | XR_SWAPCHAIN_USAGE_SAMPLED_BIT;
        config.arraySize = 1;
        config.faceCount = 1;
        config.mipCount = 1;
        config.sampleCount = 1;
        config.format = format;
        config.width = width;
        config.height = height;
        XR_CALL(xrCreateSwapchain(s, &config, &chain));
        uint32_t n{};
        XR_CALL(xrEnumerateSwapchainImages(chain, 0, &n, nullptr));
        images.resize(n, {XR_TYPE_SWAPCHAIN_IMAGE_OPENGL_ES_KHR});
        XR_CALL(xrEnumerateSwapchainImages(
            chain, n, &n, reinterpret_cast<XrSwapchainImageBaseHeader*>(images.data())));
        glGenFramebuffers(1, &fbo);
        glGenRenderbuffers(1, &depth);
        glBindRenderbuffer(GL_RENDERBUFFER, depth);
        glRenderbufferStorage(GL_RENDERBUFFER, GL_DEPTH_COMPONENT24, width, height);
        PRLOG("Eye swapchain %dx%d count=%u format=0x%x", width, height, n, int(format));
    }
    void submit(gpu::Renderer& gpu, const Pose& camera, const XrView& view,
                XrCompositionLayerProjectionView& layer, Java* readback) {
        XrSwapchainImageAcquireInfo get{XR_TYPE_SWAPCHAIN_IMAGE_ACQUIRE_INFO};
        uint32_t index = 0;
        XR_CALL(xrAcquireSwapchainImage(chain, &get, &index));
        XrSwapchainImageWaitInfo wait{XR_TYPE_SWAPCHAIN_IMAGE_WAIT_INFO};
        wait.timeout = XR_INFINITE_DURATION;
        XR_CALL(xrWaitSwapchainImage(chain, &wait));
        glBindFramebuffer(GL_FRAMEBUFFER, fbo);
        glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D,
                               images[index].image, 0);
        glFramebufferRenderbuffer(GL_FRAMEBUFFER, GL_DEPTH_ATTACHMENT, GL_RENDERBUFFER, depth);
        if (glCheckFramebufferStatus(GL_FRAMEBUFFER) != GL_FRAMEBUFFER_COMPLETE)
            throw std::runtime_error("Eye framebuffer incomplete");
        auto f = view.fov;
        auto projection = gpu::Matrix::frustum(std::tan(f.angleLeft), std::tan(f.angleRight),
                                               std::tan(f.angleDown), std::tan(f.angleUp));
        gpu.render(fbo, width, height, camera, projection, gamma);
#ifndef NDEBUG
        if (readback)
            readback->readback(fbo, width, height, "left-eye");
#else
        (void)readback;
#endif
        glFlush();
        XrSwapchainImageReleaseInfo done{XR_TYPE_SWAPCHAIN_IMAGE_RELEASE_INFO};
        XR_CALL(xrReleaseSwapchainImage(chain, &done));
        layer = {XR_TYPE_COMPOSITION_LAYER_PROJECTION_VIEW};
        layer.pose = view.pose;
        layer.fov = view.fov;
        layer.subImage.swapchain = chain;
        layer.subImage.imageRect = {{0, 0}, {width, height}};
    }
    void release() {
        if (fbo)
            glDeleteFramebuffers(1, &fbo);
        if (depth)
            glDeleteRenderbuffers(1, &depth);
        if (chain)
            xrDestroySwapchain(chain);
    }
};

class Runtime {
    Java& java;
    Context& context;
    gpu::Renderer& renderer;
    XrInstance instance{};
    XrSystemId system{};
    XrSession session{};
    XrSpace local{}, viewSpace{};
    XrSessionState status = XR_SESSION_STATE_UNKNOWN;
    Swapchain eyes[2];
    Actions actions;
    bool running = false, exiting = false, resumed = false;
    Operator op;
    Scene scene;
    Capture capture;
    XrEnvironmentBlendMode blend = XR_ENVIRONMENT_BLEND_MODE_OPAQUE;
    double lastFrame = 0, start = 0, interval = 0;
    uint64_t frameId = 0, drawCount = 0, previousDraw = 0;
    uint32_t validInputs = 0, validHands = 0;
    bool readbackDone = false;

    void initialize() {
        auto init = function<PFN_xrInitializeLoaderKHR>(XR_NULL_HANDLE, "xrInitializeLoaderKHR");
        XrLoaderInitInfoAndroidKHR load{XR_TYPE_LOADER_INIT_INFO_ANDROID_KHR};
        auto* activity = java.app->activity;
        load.applicationVM = activity->vm;
        load.applicationContext = activity->clazz;
        XR_CALL(init(reinterpret_cast<XrLoaderInitInfoBaseHeaderKHR*>(&load)));
        uint32_t n{};
        XR_CALL(xrEnumerateInstanceExtensionProperties(nullptr, 0, &n, nullptr));
        std::vector<XrExtensionProperties> extensions(n, {XR_TYPE_EXTENSION_PROPERTIES});
        XR_CALL(xrEnumerateInstanceExtensionProperties(nullptr, n, &n, extensions.data()));
        std::set<std::string> available;
        for (const auto& prop : extensions)
            available.emplace(prop.extensionName);
        std::vector<const char*> enabled{XR_KHR_ANDROID_CREATE_INSTANCE_EXTENSION_NAME,
                                         XR_KHR_OPENGL_ES_ENABLE_EXTENSION_NAME};
        auto add = [&](const char* ext) {
            if (!available.count(ext))
                return false;
            enabled.push_back(ext);
            return true;
        };
        bool standard = add(XR_BD_CONTROLLER_INTERACTION_EXTENSION_NAME);
        bool ultra = add(XR_BD_ULTRA_CONTROLLER_INTERACTION_EXTENSION_NAME);
        bool hands = add(XR_EXT_HAND_TRACKING_EXTENSION_NAME);
        bool handInteraction = add(XR_EXT_HAND_INTERACTION_EXTENSION_NAME);
        PRLOG("XR extensions=%u BD=%d Ultra=%d hand=%d handActions=%d cameraExtension=%d", n,
              standard, ultra, hands, handInteraction, int(available.count("XR_BD_camera_image")));
        XrInstanceCreateInfoAndroidKHR android{XR_TYPE_INSTANCE_CREATE_INFO_ANDROID_KHR};
        android.applicationVM = activity->vm;
        android.applicationActivity = activity->clazz;
        XrInstanceCreateInfo config{XR_TYPE_INSTANCE_CREATE_INFO, &android};
        std::strcpy(config.applicationInfo.applicationName, "PICO Robot");
        std::strcpy(config.applicationInfo.engineName, "Auromix");
        config.applicationInfo.applicationVersion = 1;
        config.applicationInfo.engineVersion = 1;
        config.applicationInfo.apiVersion = XR_MAKE_VERSION(1, 0, 34);
        config.enabledExtensionCount = uint32_t(enabled.size());
        config.enabledExtensionNames = enabled.data();
        XR_CALL(xrCreateInstance(&config, &instance));
        XrSystemGetInfo get{XR_TYPE_SYSTEM_GET_INFO};
        get.formFactor = XR_FORM_FACTOR_HEAD_MOUNTED_DISPLAY;
        XR_CALL(xrGetSystem(instance, &get, &system));
        XrSystemHandTrackingPropertiesEXT ht{XR_TYPE_SYSTEM_HAND_TRACKING_PROPERTIES_EXT};
        XrSystemProperties properties{XR_TYPE_SYSTEM_PROPERTIES};
        if (hands)
            properties.next = &ht;
        XR_CALL(xrGetSystemProperties(instance, system, &properties));
        XrGraphicsRequirementsOpenGLESKHR requirements{XR_TYPE_GRAPHICS_REQUIREMENTS_OPENGL_ES_KHR};
        auto requirementsFor = function<PFN_xrGetOpenGLESGraphicsRequirementsKHR>(
            instance, "xrGetOpenGLESGraphicsRequirementsKHR");
        XR_CALL(requirementsFor(instance, system, &requirements));
        XrGraphicsBindingOpenGLESAndroidKHR api{XR_TYPE_GRAPHICS_BINDING_OPENGL_ES_ANDROID_KHR};
        api.display = context.display;
        api.config = context.config;
        api.context = context.context;
        XrSessionCreateInfo si{XR_TYPE_SESSION_CREATE_INFO, &api};
        si.systemId = system;
        XR_CALL(xrCreateSession(instance, &si, &session));
        PRLOG("XR session created. Hand tracking support %d", int(ht.supportsHandTracking));
        actions.initialize(instance, session, standard, ultra, handInteraction,
                           hands && ht.supportsHandTracking);
        XrReferenceSpaceCreateInfo ref{XR_TYPE_REFERENCE_SPACE_CREATE_INFO};
        ref.poseInReferenceSpace = identity;
        ref.referenceSpaceType = XR_REFERENCE_SPACE_TYPE_LOCAL;
        XR_CALL(xrCreateReferenceSpace(session, &ref, &local));
        ref.referenceSpaceType = XR_REFERENCE_SPACE_TYPE_VIEW;
        XR_CALL(xrCreateReferenceSpace(session, &ref, &viewSpace));
        constexpr auto stereo = XR_VIEW_CONFIGURATION_TYPE_PRIMARY_STEREO;
        XR_CALL(xrEnumerateEnvironmentBlendModes(instance, system, stereo, 0, &n, nullptr));
        std::vector<XrEnvironmentBlendMode> modes(n);
        XR_CALL(xrEnumerateEnvironmentBlendModes(instance, system, stereo, n, &n, modes.data()));
        if (n > 0 && std::find(modes.begin(), modes.end(), blend) == modes.end())
            blend = modes.front();
        XR_CALL(xrEnumerateViewConfigurationViews(instance, system, stereo, 0, &n, nullptr));
        if (n != 2)
            throw std::runtime_error("Stereo views required");
        XrViewConfigurationView views[2] = {{XR_TYPE_VIEW_CONFIGURATION_VIEW},
                                            {XR_TYPE_VIEW_CONFIGURATION_VIEW}};
        XR_CALL(xrEnumerateViewConfigurationViews(instance, system, stereo, 2, &n, views));
        XR_CALL(xrEnumerateSwapchainFormats(session, 0, &n, nullptr));
        std::vector<int64_t> formats(n);
        XR_CALL(xrEnumerateSwapchainFormats(session, n, &n, formats.data()));
        int64_t chosen = 0;
        for (auto format : {GL_SRGB8_ALPHA8, GL_RGBA8}) {
            if (std::find(formats.begin(), formats.end(), format) != formats.end()) {
                chosen = format;
                break;
            }
        }
        if (!chosen)
            throw std::runtime_error("Missing RGBA swapchain format");
        for (int i = 0; i < 2; ++i)
            eyes[i].open(session, views[i], chosen);
    }
    void events() {
        while (true) {
            XrEventDataBuffer event{XR_TYPE_EVENT_DATA_BUFFER};
            XrResult result = xrPollEvent(instance, &event);
            if (result == XR_EVENT_UNAVAILABLE)
                break;
            XR_CALL(result);
            if (event.type == XR_TYPE_EVENT_DATA_SESSION_STATE_CHANGED) {
                auto state = reinterpret_cast<XrEventDataSessionStateChanged*>(&event)->state;
                if (status == XR_SESSION_STATE_FOCUSED && state != status) {
                    op.cell.suspend();
                    op.cell.recording = false;
                    capture.stop();
                    op.cursor.reset();
                }
                status = state;
                PRLOG("XR state %d, submitted=%llu", int(status), (unsigned long long)drawCount);
                if (state == XR_SESSION_STATE_READY && !running) {
                    XrSessionBeginInfo begin{XR_TYPE_SESSION_BEGIN_INFO};
                    begin.primaryViewConfigurationType = XR_VIEW_CONFIGURATION_TYPE_PRIMARY_STEREO;
                    XR_CALL(xrBeginSession(session, &begin));
                    running = true;
                    lastFrame = 0;
                }
                if (state == XR_SESSION_STATE_STOPPING && running) {
                    XR_CALL(xrEndSession(session));
                    running = false;
                }
                if (state == XR_SESSION_STATE_EXITING || state == XR_SESSION_STATE_LOSS_PENDING)
                    exiting = true;
            } else if (event.type == XR_TYPE_EVENT_DATA_INSTANCE_LOSS_PENDING)
                exiting = true;
            else if (event.type == XR_TYPE_EVENT_DATA_INTERACTION_PROFILE_CHANGED)
                actions.profiles(session);
            else if (event.type == XR_TYPE_EVENT_DATA_REFERENCE_SPACE_CHANGE_PENDING) {
                op.centered = false;
                op.cell.suspend();
            }
        }
    }
    void frame() {
        XrFrameWaitInfo wi{XR_TYPE_FRAME_WAIT_INFO};
        XrFrameState f{XR_TYPE_FRAME_STATE};
        XR_CALL(xrWaitFrame(session, &wi, &f));
        XrFrameBeginInfo bi{XR_TYPE_FRAME_BEGIN_INFO};
        XR_CALL(xrBeginFrame(session, &bi));
        ++frameId;
        Observations obs{};
        obs.predicted = f.predictedDisplayTime;
        XrCompositionLayerProjectionView views[2]{};
        XrCompositionLayerProjection projection{XR_TYPE_COMPOSITION_LAYER_PROJECTION};
        XrCompositionLayerBaseHeader* layer =
            reinterpret_cast<XrCompositionLayerBaseHeader*>(&projection);
        bool draw = false;
        const bool focused = status == XR_SESSION_STATE_FOCUSED && resumed;
        double t = now();
        float dt = float(lastFrame == 0 ? 0 : t - lastFrame);
        lastFrame = t;
        if (f.shouldRender) {
            XrViewLocateInfo locate{XR_TYPE_VIEW_LOCATE_INFO};
            locate.viewConfigurationType = XR_VIEW_CONFIGURATION_TYPE_PRIMARY_STEREO;
            locate.space = local;
            locate.displayTime = f.predictedDisplayTime;
            XrViewState flags{XR_TYPE_VIEW_STATE};
            uint32_t n = 0;
            XR_CALL(xrLocateViews(session, &locate, &flags, 2, &n, obs.eyes));
            obs.viewFlags = flags.viewStateFlags;
            constexpr auto required =
                XR_VIEW_STATE_ORIENTATION_VALID_BIT | XR_VIEW_STATE_POSITION_VALID_BIT;
            if (n == 2 && (flags.viewStateFlags & required) == required) {
                obs.head.locate(viewSpace, local, obs.predicted);
                if (focused)
                    actions.poll(session, local, obs);
                obs.sampleNs = uint64_t(now() * 1e9);
                for (int i = 0; i < 2; ++i) {
                    validInputs += tracked(obs.device[i].grip.flags);
                    validHands += obs.device[i].handActive;
                }
                op.update(obs, focused, dt);
                java.dashboard(renderer, op.cell, op.cursor);
                scene.draw(op.cell, op.cursor, op.pointer, op.laser);
                renderer.prepare(scene, op.cell.state.cube.p);
                for (int i = 0; i < 2; ++i) {
                    bool dump = java.scenario == "eye" && i == 0 && drawCount >= 8 && !readbackDone;
                    Pose camera = op.origin.inverse() * fromXR(obs.eyes[i].pose);
                    eyes[i].submit(renderer, camera, obs.eyes[i], views[i], dump ? &java : nullptr);
                    if (dump)
                        readbackDone = true;
                }
                projection.space = local;
                projection.viewCount = 2;
                projection.views = views;
                draw = true;
            }
        }
        XrFrameEndInfo end{XR_TYPE_FRAME_END_INFO};
        end.displayTime = f.predictedDisplayTime;
        end.environmentBlendMode = blend;
        end.layerCount = draw ? 1 : 0;
        end.layers = draw ? &layer : nullptr;
        XR_CALL(xrEndFrame(session, &end));
        if (draw) {
            ++drawCount;
            if (drawCount == 1)
                PRLOG("XR first stereo submitted state=%d flags=%d GL=%x", int(status),
                      int(obs.viewFlags), glGetError());
            capture.submit(java, op.cell, obs, op.origin, frameId, uint64_t(now() * 1e9),
                           eyes[0].width, eyes[0].height);
        } else if (op.cell.engaged)
            op.cell.suspend();
        if (t - interval > 5) {
            PRLOG("XR frames=%llu stereo=%llu rate=%.1f state=%d controllerSamples=%u "
                  "handSamples=%u sim=%.2fs GL=%x",
                  (unsigned long long)frameId, (unsigned long long)drawCount,
                  (drawCount - previousDraw) / (t - interval), int(status), validInputs, validHands,
                  op.cell.state.time(), glGetError());
            previousDraw = drawCount;
            interval = t;
            validInputs = validHands = 0;
        }
    }
    static void lifecycle(android_app* app, int32_t cmd) {
        auto* self = static_cast<Runtime*>(app->userData);
        if (!self)
            return;
        if (cmd == APP_CMD_RESUME) {
            self->resumed = true;
            self->lastFrame = 0;
        }
        if (cmd == APP_CMD_PAUSE || cmd == APP_CMD_STOP) {
            self->resumed = false;
            self->op.cell.suspend();
            self->op.cell.recording = false;
            self->capture.stop();
        }
        if (cmd == APP_CMD_DESTROY)
            self->exiting = true;
    }
    static int32_t key(android_app* app, AInputEvent* event) {
        if (AInputEvent_getType(event) != AINPUT_EVENT_TYPE_KEY ||
            AKeyEvent_getAction(event) != AKEY_EVENT_ACTION_DOWN ||
            AKeyEvent_getRepeatCount(event) != 0)
            return 0;
        auto* self = static_cast<Runtime*>(app->userData);
        if (!self)
            return 0;
        Action a = Action::None;
        switch (AKeyEvent_getKeyCode(event)) {
        case AKEYCODE_SPACE:
            a = Action::Pause;
            break;
        case AKEYCODE_R:
            a = Action::Reset;
            break;
        case AKEYCODE_M:
            a = Action::Robot;
            break;
        case AKEYCODE_P:
            a = Action::Algorithm;
            break;
        case AKEYCODE_H:
            a = Action::Guide;
            break;
        case AKEYCODE_L:
            a = Action::Language;
            break;
        case AKEYCODE_C:
            a = Action::Center;
            break;
        case AKEYCODE_U:
            a = Action::Backend;
            break;
        case AKEYCODE_TAB:
            a = Action::Arm;
            break;
        case AKEYCODE_DPAD_UP:
            a = Action::Away;
            break;
        case AKEYCODE_DPAD_DOWN:
            a = Action::Near;
            break;
        case AKEYCODE_DPAD_LEFT:
            a = Action::Left;
            break;
        case AKEYCODE_DPAD_RIGHT:
            a = Action::Right;
            break;
        case AKEYCODE_Q:
            a = Action::Lower;
            break;
        case AKEYCODE_E:
            a = Action::Raise;
            break;
        case AKEYCODE_G:
            a = Action::Grip;
            break;
        case AKEYCODE_V:
            a = Action::Replay;
            break;
        case AKEYCODE_ENTER:
            a = self->op.cursor.hover;
            break;
        case AKEYCODE_BACK:
            self->exiting = true;
            return 1;
        default:
            return 0;
        }
        self->op.action(a, now());
        return 1;
    }

  public:
    Runtime(Java& bridge, Context& egl, gpu::Renderer& gpu)
        : java(bridge), context(egl), renderer(gpu) {}
    ~Runtime() {
        java.app->userData = nullptr;
        java.app->onAppCmd = nullptr;
        java.app->onInputEvent = nullptr;
        capture.stop();
        if (session && running)
            xrRequestExitSession(session);
        for (auto& eye : eyes)
            eye.release();
        actions.release();
        if (local)
            xrDestroySpace(local);
        if (viewSpace)
            xrDestroySpace(viewSpace);
        if (session)
            xrDestroySession(session);
        if (instance)
            xrDestroyInstance(instance);
    }
    void run() {
        java.app->userData = this;
        java.app->onAppCmd = lifecycle;
        java.app->onInputEvent = key;
        resumed = java.app->activityState == APP_CMD_RESUME;
        initialize();
        start = interval = now();
        while (!java.app->destroyRequested && !exiting) {
            pump(java.app, running ? 0 : 20);
            if (java.app->destroyRequested || exiting)
                break;
            events();
            if (running && !exiting)
                frame();
        }
    }
};
} // namespace headset
