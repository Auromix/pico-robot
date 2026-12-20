// Standalone CPU dynamics. Model acquisition and storage live in the app adapter.
#pragma once
#include "model.hpp"
#include <functional>
#include <mujoco/mujoco.h>
#include <string>

namespace pr {
class Standalone final : public Physics {
  public:
    using Source = std::function<std::string(const Robot&, const World&)>;
    Source source;
    std::string error;
    Standalone() = default;
    Standalone(const Standalone&) = delete;
    Standalone& operator=(const Standalone&) = delete;
    ~Standalone() override { clear(); }
    const State& state() const override { return current; }
    bool reset(const Robot& robot, const World& world, const Layout& layout) override {
        error.clear();
        if ((&robot != r || &world != w || !data) && !load(robot, world))
            return false;
        if (!initialise(current, robot, world, layout))
            return fail("invalid initial pose");
        mj_resetData(m, data);
        for (int a = 0; a < r->arms; ++a) {
            const Arm& arm = current.arms[a];
            previous[a] = arm;
            for (int j = 0; j < r->dof(a) + 2; ++j)
                data->qpos[starts[a] + j] = arm.q[slot(a, j)];
        }
        for (int i = 0; i < w->count; ++i)
            if (w->items[i].movable()) {
                Pose pose = layout[i].pose;
                if (!pose.valid() || pose.p.norm() > 150.f)
                    return fail("invalid placement");
                auto* dst = data->qpos + bodies[i].pos;
                dst[0] = pose.p.x;
                dst[1] = pose.p.y;
                dst[2] = pose.p.z;
                dst[3] = pose.r.w;
                dst[4] = pose.r.x;
                dst[5] = pose.r.y;
                dst[6] = pose.r.z;
            }
        mj_forward(m, data);
        return publish();
    }

    bool advance(const Command& command) override {
        if (!m || !data || !error.empty() || !validAction(*w, command.action))
            return false;
        Arm goals[maxArms];
        for (int a = 0; a < r->arms; ++a)
            if (!solve(*r, a, command.arms[a], goals[a]))
                return false;
        mju_zero(data->qfrc_applied, m->nv);
        mju_zero(data->xfrc_applied, 6 * m->nbody);
        for (int a = 0; a < r->arms; ++a) {
            const auto& c = r->rig->chains[a];
            for (int j = 0; j < c.axes + 2; ++j) {
                const bool pad = j >= c.axes;
                int k = slot(a, j);
                int index = starts[a] + j;
                float vmax = pad ? .18f : c.joints[j].velocity;
                float bound = pad ? 15.f : c.joints[j].effort;
                float kp = pad ? 1850.f : c.joints[j].kp;
                float kd = pad ? 19.f : c.joints[j].kd;
                float& last = previous[a].q[k];
                float rate = bounded((goals[a].q[k] - last) / physicsDt, -vmax, vmax);
                last += rate * physicsDt;
                double tau = kp * (last - data->qpos[index]) +
                             kd * ((pad ? 0.f : rate) - data->qvel[index]) + data->qfrc_bias[index];
                if (!std::isfinite(tau))
                    return fail("invalid effort");
                data->qfrc_applied[index] = bounded(float(tau), -bound, bound);
            }
        }
        if (command.action.item >= 0)
            interact(command.action);
        mj_step(m, data);
        if (data->warning[mjWARN_BADQACC].number || data->warning[mjWARN_BADQVEL].number ||
            data->warning[mjWARN_BADQPOS].number)
            return fail("solver warning");
        mj_kinematics(m, data);
        ++current.step;
        return publish();
    }

  private:
    struct Address {
        int body = -1, pos = -1, vel = -1;
    };
    Address bodies[maxObjects]{};
    int starts[maxArms]{}, fingers[maxArms][2]{};
    Arm previous[maxArms]{};
    State current{};
    const Robot* r = nullptr;
    const World* w = nullptr;
    mjModel* m = nullptr;
    mjData* data = nullptr;
    int slot(int a, int j) const { return j < r->dof(a) ? j : maxAxes + j - r->dof(a); }
    bool fail(const char* why) {
        error = why;
        return false;
    }
    void clear() {
        if (data)
            mj_deleteData(data);
        if (m)
            mj_deleteModel(m);
        m = nullptr;
        data = nullptr;
        r = nullptr;
        w = nullptr;
    }
    static Vec vec(const mjtNum* u) { return {float(u[0]), float(u[1]), float(u[2])}; }
    static Quat rotation(const mjtNum* q) {
        return {float(q[1]), float(q[2]), float(q[3]), float(q[0])};
    }
    bool load(const Robot& robot, const World& world) {
        clear();
        if (!source || mj_version() != mjVERSION_HEADER)
            return fail("missing or incompatible MuJoCo");
        std::string text = source(robot, world);
        if (text.empty() || text.size() > 2000000)
            return fail("model missing or too large");
        const auto binding = "<!-- PR3 " + std::string(robot.fingerprint) + " " +
                             std::string(world.fingerprint) + " -->";
        if (text.compare(0, binding.size(), binding) != 0)
            return fail("local motion model does not match robot and scene");
        char message[512]{};
        mjSpec* desc = mj_parseXMLString(text.c_str(), nullptr, message, sizeof(message));
        if (!desc)
            return fail(message);
        m = mj_compile(desc, nullptr);
        if (!m)
            error = mjs_getError(desc);
        mj_deleteSpec(desc);
        if (!m)
            return false;
        if (std::abs(m->opt.timestep - physicsDt) > 1e-8)
            return fail("timestep mismatch");
        int q = 0, v = 0;
        for (int a = 0; a < robot.arms; ++a) {
            starts[a] = q;
            for (int j = 0; j < robot.dof(a); ++j) {
                auto& axis = robot.rig->chains[a].joints[j];
                int id = mj_name2id(m, mjOBJ_JOINT, axis.name.data());
                if (id < 0 || m->jnt_qposadr[id] != q || m->jnt_dofadr[id] != v)
                    return fail("robot joint mismatch");
                ++q;
                ++v;
            }
            for (int j = 0; j < 2; ++j) {
                std::string prefix = "arm" + std::to_string(a) + "_";
                int id = mj_name2id(m, mjOBJ_BODY, (prefix + "finger" + std::to_string(j)).c_str());
                if (id < 0 || m->body_geomnum[id] != 1)
                    return fail("missing finger geometry");
                fingers[a][j] = m->body_geomadr[id];
                int slide =
                    mj_name2id(m, mjOBJ_JOINT, (prefix + "slide" + std::to_string(j)).c_str());
                if (slide < 0 || m->jnt_qposadr[slide] != q || m->jnt_dofadr[slide] != v)
                    return fail("finger axis mismatch");
                ++q;
                ++v;
            }
        }
        for (int i = 0; i < world.count; ++i) {
            const auto& item = world.items[i];
            std::string key(item.id);
            int body = mj_name2id(m, mjOBJ_BODY, ("obj_" + key).c_str());
            if (body < 0)
                return fail("missing scene body");
            bodies[i] = {body, q, v};
            if (item.motion == Constraint::Fixed)
                continue;
            int id = mj_name2id(m, mjOBJ_JOINT, ("dof_" + key).c_str());
            if (id < 0 || m->jnt_qposadr[id] != q || m->jnt_dofadr[id] != v)
                return fail("scene axis mismatch");
            q += item.movable() ? 7 : item.motion == Constraint::Ball ? 4 : 1;
            v += item.movable() ? 6 : item.motion == Constraint::Ball ? 3 : 1;
        }
        if (q != m->nq || v != m->nv)
            return fail("unknown degree of freedom");
        data = mj_makeData(m);
        if (!data)
            return fail("state allocation failed");
        r = &robot;
        w = &world;
        return true;
    }

    void interact(const Manipulation& c) {
        const auto& item = w->items[c.item];
        Address b = bodies[c.item];
        const auto* vel = data->qvel + b.vel;
        auto* dst = data->qfrc_applied + b.vel;
        if (item.movable()) {
            Vec force = ((c.point - current.objects[c.item].pose.p) * 119.f - vec(vel) * 20.f -
                         w->gravity) *
                        item.mass;
            auto f = limit(force, std::max(15.f, item.mass * 28.f));
            auto* applied = data->xfrc_applied + 6 * b.body;
            applied[0] = f.x;
            applied[1] = f.y;
            applied[2] = f.z;
        } else if (item.motion == Constraint::Ball) {
            Quat q = rotation(data->qpos + b.pos);
            Vec tau = (item.axis * c.value - q.xyz() * (q.w >= 0 ? 2.f : -2.f)) * .275f -
                      vec(vel) * .048f;
            dst[0] = bounded(tau.x, -item.force, item.force);
            dst[1] = bounded(tau.y, -item.force, item.force);
            dst[2] = bounded(tau.z, -item.force, item.force);
        } else {
            float kp = 0, kd = 0;
            if (item.motion == Constraint::Slide) {
                kp = item.sprung ? 640.f : 535.f;
                kd = item.sprung ? 12.f : 53.f;
            } else {
                kp = item.mass < .2f ? .412f : 37.f * item.mass / 2.6f;
                kd = item.mass < .2f ? .021f : 5.2f * item.mass / 2.6f;
            }
            *dst = bounded(kp * (c.value - float(data->qpos[b.pos])) - kd * float(*vel),
                           -item.force, item.force);
        }
    }
    bool publish() {
        for (int a = 0; a < r->arms; ++a) {
            auto& arm = current.arms[a];
            for (int j = 0; j < r->dof(a) + 2; ++j) {
                float value = float(data->qpos[starts[a] + j]);
                if (!std::isfinite(value))
                    return fail("invalid joint state");
                arm.q[slot(a, j)] = value;
            }
            arm.normal[0] = arm.normal[1] = 0;
        }
        for (int i = 0; i < w->count; ++i) {
            const auto& item = w->items[i];
            auto& state = current.objects[i];
            auto b = bodies[i];
            state.pose = {vec(data->xpos + 3 * b.body), rotation(data->xquat + 4 * b.body)};
            if (!state.pose.valid())
                return fail("invalid body state");
            if (item.motion == Constraint::Ball) {
                auto q = rotation(data->qpos + b.pos);
                state.value = 2.f * std::atan2(q.xyz().dot(item.axis) * (q.w < 0 ? -1.f : 1.f),
                                               std::abs(q.w));
            } else if (item.driven())
                state.value = float(data->qpos[b.pos]);
        }
        for (int i = 0; i < data->ncon; ++i) {
            const auto& contact = data->contact[i];
            if (contact.efc_address < 0)
                continue;
            for (int a = 0; a < r->arms; ++a)
                for (int j = 0; j < 2; ++j) {
                    int id = fingers[a][j];
                    if (contact.geom[0] != id && contact.geom[1] != id)
                        continue;
                    mjtNum force[6]{};
                    mj_contactForce(m, data, i, force);
                    current.arms[a].normal[j] += float(force[0]);
                }
        }
        return true;
    }
};
} // namespace pr
