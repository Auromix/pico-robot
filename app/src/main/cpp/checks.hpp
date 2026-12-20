#pragma once
#include "android.hpp"
namespace headset {
#ifndef NDEBUG
inline void gallery(Java& java, gpu::Renderer& renderer) {
    constexpr int w = 1920, h = 1152;
    GLuint fb{}, tex{}, depth{};
    glGenFramebuffers(1, &fb);
    glBindFramebuffer(GL_FRAMEBUFFER, fb);
    glGenTextures(1, &tex);
    glBindTexture(GL_TEXTURE_2D, tex);
    glTexStorage2D(GL_TEXTURE_2D, 1, GL_RGBA8, w, h);
    glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, tex, 0);
    glGenRenderbuffers(1, &depth);
    glBindRenderbuffer(GL_RENDERBUFFER, depth);
    glRenderbufferStorage(GL_RENDERBUFFER, GL_DEPTH_COMPONENT24, w, h);
    glFramebufferRenderbuffer(GL_FRAMEBUFFER, GL_DEPTH_ATTACHMENT, GL_RENDERBUFFER, depth);
    if (glCheckFramebufferStatus(GL_FRAMEBUFFER) != GL_FRAMEBUFFER_COMPLETE)
        throw std::runtime_error("Preview framebuffer incomplete");
    Workcell a;
    Scene scene;
    Cursor cursor;
    for (int i = 0; i < robotCount; ++i) {
        a.robotIndex = i;
        a.english = i == 1;
        a.reset(now());
        for (int k = 0; k < 760; ++k)
            a.update(now(), .01f);
        java.dashboard(renderer, a, cursor, true);
        scene.draw(a, cursor);
        renderer.prepare(scene, a.state.cube.p);
        const Pose camera{{0, -.94f, .414f}, Quat::axis(right, -.26f)};
        renderer.render(fb, w, h, camera, gpu::Matrix::frustum(-.72f, .72f, -.432f, .432f), true);
        java.readback(fb, w, h, a.robot().id.data());
        PRLOG("Gallery %s shapes=%d error=%x", a.robot().id.data(), int(scene.parts.size()),
              glGetError());
        for (int k = 0; k < 500; ++k)
            a.update(now(), .01f);
        PRLOG("Local %s lift=%.2fmm hold=%.3f settle=%.3f pass=%d", a.robot().id.data(),
              a.score.lift * 1000, a.score.bestHold, a.score.settle, a.score.success);
        if (!a.score.success)
            throw std::runtime_error("Offline transfer failed");
        pump(java.app);
    }
    glDeleteFramebuffers(1, &fb);
    glDeleteRenderbuffers(1, &depth);
    glDeleteTextures(1, &tex);
}
inline void liveCheck(Java& java) {
    Workcell a;
    a.host = true;
    for (int i = 0; i < robotCount && !java.app->destroyRequested; ++i) {
        a.robotIndex = i;
        const auto t = now();
        a.reset(t);
        double maxRTT = 0;
        while (!java.app->destroyRequested && now() - t < 135 && !a.stopped() &&
               a.state.time() < 12.4f) {
            pump(java.app, 10);
            a.update(now(), .01f);
            maxRTT = std::max(maxRTT, a.link.rtt);
        }
        PRLOG("USB %s phase=%d step=%llu samples=%llu max_rtt_ms=%.1f lift=%.2fmm hold=%.3f "
              "settle=%.3f pass=%d",
              a.robot().id.data(), int(a.link.phase), (unsigned long long)a.state.step,
              (unsigned long long)a.link.received, maxRTT * 1000, a.score.lift * 1000,
              a.score.bestHold, a.score.settle, a.score.success);
        if (!a.score.success || !a.link.newton)
            throw std::runtime_error("USB transfer failed");
        a.act(Action::Replay, now());
        if (!a.replay || a.link.phase != Connection::Phase::Local)
            throw std::runtime_error("Replay isolation");
        a.act(Action::Forward, now());
        if (a.state.step < 500)
            throw std::runtime_error("Replay seek");
    }
}
#endif
} // namespace headset
