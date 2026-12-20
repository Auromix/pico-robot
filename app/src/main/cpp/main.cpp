#include "checks.hpp"
#include "runtime.hpp"
using namespace headset;
void android_main(android_app* app) {
    try {
        Java java(app);
        pump(app);
        Context context;
        context.open();
        gpu::Renderer renderer;
        renderer.initialize();
#ifndef NDEBUG
        if (java.scenario == "usb")
            liveCheck(java);
        else if (java.scenario == "gallery")
            gallery(java, renderer);
        else
#endif
        {
            Runtime runtime(java, context, renderer);
            runtime.run();
        }
        renderer.release();
        PRLOG("Finished normally");
    } catch (const std::exception& e) {
        PRERR("Stopped: %s", e.what());
    }
    ANativeActivity_finish(app->activity);
    while (!app->destroyRequested)
        pump(app, 100);
}
