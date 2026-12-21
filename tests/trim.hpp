// Feed synthetic tracking samples through the same policy and solver adapters as the menu.
#pragma once
#include <iostream>
#include <picorobot/workcell.hpp>

namespace test {
inline pr::BodyInput stance(pr::Vec shift = {}, pr::Pose origin = {}) {
    pr::BodyInput body;
    body.mask = 7;
    body.poses[0] = origin * pr::Pose{pr::Vec{0, 0, .95f} + shift};
    body.poses[1] = origin * pr::Pose{{-.16f, 0, .065f}};
    body.poses[2] = origin * pr::Pose{{.16f, 0, .065f}};
    return body;
}
inline pr::Target measured(const pr::Workcell& cell, int arm) {
    return pr::observed(cell.robot(), arm, cell.state.arms[arm]);
}

template <class Advance> bool exerciseTrim(pr::Workcell& cell, Advance advance) {
    if (!cell.connected() || !cell.paused || !cell.run(true) || !advance(240))
        return false;
    cell.hold();
    const int a = cell.arm;
    const auto target = measured(cell, a);
    const auto other = measured(cell, 0);
    cell.body = stance();
    if (!cell.algorithm(pr::Mode::Trim) || !cell.paused || !cell.run(true))
        return false;
    cell.body = stance({.09f, 0, .02f});
    if (!advance(460) || cell.paused || cell.mode != pr::Mode::Trim)
        return false;
    const auto result = measured(cell, a);
    const auto delta = result.p - target.p;
    std::cout << "  " << cell.robot().id << " trim_mm=" << delta.x * 1000
              << " cross_mm=" << delta.y * 1000 << " vertical_mm=" << delta.z * 1000 << std::endl;
    if ((delta - pr::right * .018f).norm() > .0025f ||
        (result.r * target.r.inverse()).xyz().norm() > .01f ||
        std::abs(target.close - result.close) > .01f ||
        (a && (measured(cell, 0).p - other.p).norm() > .0025f))
        return false;
    cell.body.mask &= ~(1u << pr::BodyInput::LeftLeg);
    cell.update(cell.clock, .01f);
    if (!cell.paused || cell.mode != pr::Mode::Direct || cell.budget != 0 ||
        cell.note != pr::Note::Tracking)
        return false;
    cell.body = stance();
    cell.update(cell.clock, .01f);
    cell.body = {};
    return cell.paused && cell.mode == pr::Mode::Direct && cell.connected();
}
} // namespace test
