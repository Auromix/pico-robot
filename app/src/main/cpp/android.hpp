#pragma once
#include "gpu.hpp"
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <android/bitmap.h>
#include <android_native_app_glue.h>
#include <chrono>
#include <jni.h>

namespace headset {
using namespace pr;
inline double now() {
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch())
        .count();
}
class Context {
    EGLSurface surface = EGL_NO_SURFACE;

  public:
    EGLDisplay display = EGL_NO_DISPLAY;
    EGLConfig config{};
    EGLContext context = EGL_NO_CONTEXT;
    void open() {
        display = eglGetDisplay(EGL_DEFAULT_DISPLAY);
        if (display == EGL_NO_DISPLAY || !eglInitialize(display, nullptr, nullptr))
            throw std::runtime_error("EGL initialization");
        const EGLint options[] = {EGL_RENDERABLE_TYPE,
                                  EGL_OPENGL_ES3_BIT_KHR,
                                  EGL_SURFACE_TYPE,
                                  EGL_PBUFFER_BIT,
                                  EGL_RED_SIZE,
                                  8,
                                  EGL_GREEN_SIZE,
                                  8,
                                  EGL_BLUE_SIZE,
                                  8,
                                  EGL_ALPHA_SIZE,
                                  8,
                                  EGL_NONE};
        EGLint n{};
        if (!eglChooseConfig(display, options, &config, 1, &n) || n < 1)
            throw std::runtime_error("No GLES3 config");
        const EGLint version[] = {EGL_CONTEXT_CLIENT_VERSION, 3, EGL_NONE};
        context = eglCreateContext(display, config, EGL_NO_CONTEXT, version);
        const EGLint tiny[] = {EGL_WIDTH, 16, EGL_HEIGHT, 16, EGL_NONE};
        surface = eglCreatePbufferSurface(display, config, tiny);
        if (context == EGL_NO_CONTEXT || surface == EGL_NO_SURFACE ||
            !eglMakeCurrent(display, surface, surface, context))
            throw std::runtime_error("EGL context creation");
        PRLOG("GPU %s, %s", glGetString(GL_RENDERER), glGetString(GL_VERSION));
    }
    ~Context() {
        if (display == EGL_NO_DISPLAY)
            return;
        eglMakeCurrent(display, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
        if (surface != EGL_NO_SURFACE)
            eglDestroySurface(display, surface);
        if (context != EGL_NO_CONTEXT)
            eglDestroyContext(display, context);
        eglTerminate(display);
    }
};
struct Java {
    android_app* app;
    JNIEnv* env{};
    jobject activity{};
    jclass type{};
    std::string scenario, dir;
    jmethodID panel{}, exportFrame{};
    explicit Java(android_app* native) : app(native) {
        native->activity->vm->AttachCurrentThread(&env, nullptr);
        activity = native->activity->clazz;
        type = env->GetObjectClass(activity);
        scenario = text("debugScenario");
        dir = text("folder");
        panel = env->GetMethodID(type, "panel", "(Ljava/lang/String;[I)Landroid/graphics/Bitmap;");
        exportFrame =
            env->GetMethodID(type, "exportFrame", "(Ljava/nio/ByteBuffer;IILjava/lang/String;)V");
    }
    ~Java() {
        if (type)
            env->DeleteLocalRef(type);
        app->activity->vm->DetachCurrentThread();
    }
    void check() {
        if (env->ExceptionCheck()) {
            env->ExceptionDescribe();
            env->ExceptionClear();
            throw std::runtime_error("Android platform method failed");
        }
    }
    std::string text(const char* method) {
        auto m = env->GetMethodID(type, method, "()Ljava/lang/String;");
        auto s = static_cast<jstring>(env->CallObjectMethod(activity, m));
        check();
        auto chars = env->GetStringUTFChars(s, nullptr);
        std::string value(chars);
        env->ReleaseStringUTFChars(s, chars);
        env->DeleteLocalRef(s);
        return value;
    }
    double previous = -1;
    Action previousHover = Action::None;
    int previousFlags = -1;
    void dashboard(gpu::Renderer& renderer, const Workcell& a, const Cursor& cursor,
                   bool force = false) {
        double t = now();
        int flags = a.paused + 2 * a.replay + 4 * a.guide + 8 * a.recording + 16 * a.english +
                    32 * a.confirmRecord + 64 * a.stopped() + 128 * a.ready() + 256 * int(a.mode) +
                    1024 * a.robotIndex;
        if (!force && t - previous < .185 && cursor.hover == previousHover &&
            previousFlags == flags)
            return;
        previous = t;
        previousHover = cursor.hover;
        previousFlags = flags;
        const auto& arm = a.state.arms[a.active];
        jint values[] = {int(a.mode),
                         a.active,
                         a.robot().arms,
                         a.host,
                         int(a.link.phase),
                         a.paused,
                         a.replay,
                         a.guide,
                         a.recording,
                         int(cursor.hover),
                         a.stopped(),
                         a.english,
                         a.limited,
                         int(a.state.time() * 10),
                         int(std::round(a.score.lift * 1000)),
                         int(a.score.bestHold * 10),
                         int(a.score.settle * 10),
                         arm.normal[0] > .01f,
                         arm.normal[1] > .01f,
                         a.score.success,
                         a.confirmRecord,
                         a.link.newton,
                         a.engaged,
                         a.canReplay(),
                         int(a.target.arms[a.active].close * 100),
                         int(a.progress() * 1000)};
        constexpr int N = sizeof(values) / sizeof(jint);
        jintArray contents = env->NewIntArray(N);
        env->SetIntArrayRegion(contents, 0, N, values);
        jstring label = env->NewStringUTF(a.robot().name.data());
        jobject bitmap = env->CallObjectMethod(activity, panel, label, contents);
        check();
        AndroidBitmapInfo info{};
        void* pixels = nullptr;
        if (!bitmap || AndroidBitmap_getInfo(env, bitmap, &info) != 0 ||
            info.format != ANDROID_BITMAP_FORMAT_RGBA_8888 || info.width != gpu::Renderer::atlasW ||
            info.height != gpu::Renderer::atlasH ||
            AndroidBitmap_lockPixels(env, bitmap, &pixels) != 0)
            throw std::runtime_error("Invalid dashboard atlas");
        glPixelStorei(GL_UNPACK_ROW_LENGTH, GLint(info.stride / 4));
        renderer.setUI(pixels);
        glPixelStorei(GL_UNPACK_ROW_LENGTH, 0);
        AndroidBitmap_unlockPixels(env, bitmap);
        env->DeleteLocalRef(bitmap);
        env->DeleteLocalRef(label);
        env->DeleteLocalRef(contents);
    }
    void readback(GLuint fb, int width, int height, const char* name) {
        std::vector<uint32_t> rgba(size_t(width) * height);
        glBindFramebuffer(GL_FRAMEBUFFER, fb);
        glReadPixels(0, 0, width, height, GL_RGBA, GL_UNSIGNED_BYTE, rgba.data());
        glBindFramebuffer(GL_FRAMEBUFFER, 0);
        for (int i = 0; i < height / 2; ++i)
            std::swap_ranges(rgba.begin() + i * width, rgba.begin() + (i + 1) * width,
                             rgba.begin() + (height - i - 1) * width);
        auto buffer = env->NewDirectByteBuffer(rgba.data(), jlong(rgba.size() * 4));
        auto title = env->NewStringUTF(name);
        env->CallVoidMethod(activity, exportFrame, buffer, width, height, title);
        check();
        env->DeleteLocalRef(title);
        env->DeleteLocalRef(buffer);
    }
};
inline void pump(android_app* app, int timeout = 0) {
    android_poll_source* source = nullptr;
    for (int i = 0; i < 32; ++i) {
        int r = ALooper_pollOnce(timeout, nullptr, nullptr, reinterpret_cast<void**>(&source));
        if (r < 0)
            break;
        if (source)
            source->process(app, source);
        if (app->destroyRequested)
            break;
        timeout = 0;
    }
}
} // namespace headset
