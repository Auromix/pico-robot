#pragma once
#include "wire.hpp"
#include <fcntl.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <poll.h>
#include <sys/socket.h>
#include <unistd.h>

namespace pr {
// Keep long solver batches from consuming most of the disconnect deadline. Clock time
// influences the number of fixed steps requested, never the step size or the lease.
struct StepWindow {
    int limit = 12;
    int fast = 0;

    int next(int queued) const { return std::clamp(queued, 0, limit); }

    void acknowledge(int steps, double seconds, bool firstPoll = false) {
        if (steps <= 0)
            return; // A paused poll contains no timing information on the solver.
        // A client polling every 40 ms cannot observe a 5 ms reply any earlier.
        // Only a complete reply in the next poll gets this allowance. Reads
        // spanning several polls keep the shorter thresholds. The lease is unchanged.
        if (seconds > (firstPoll ? .075 : .055)) {
            limit = std::max(4, std::min(limit / 2, steps));
            fast = 0;
        } else if (seconds < (firstPoll ? .050 : .032) && steps >= limit - 1) {
            if (++fast >= 5) {
                limit = std::min(wire::maxSteps, limit + 1);
                fast = 0;
            }
        } else {
            fast = 0;
        }
    }
};

// A single outstanding transaction bounds both the command backlog and the
// age of a reply. The XR thread never blocks on a host or on name resolution.
class Connection {
  public:
    enum class Phase { Local, Opening, Loading, Connected, Lost, Mismatch, Rejected };
    Connection() = default;
    Connection(const Connection&) = delete;
    Connection& operator=(const Connection&) = delete;
    ~Connection() { closeSocket(); }
    Phase phase = Phase::Local;
    uint64_t epoch{}, seq{}, received{};
    bool plugin = false, newton = false;
    double rtt = 0, expiredAfter = 0;
    StepWindow window{};
    State last{};
    void stop(Phase reason = Phase::Local) {
        closeSocket();
        phase = reason;
        in.clear();
        out.clear();
        waiting = false;
        queuedLastTick = false;
        received = 0;
        window = {};
        plugin = newton = false;
        rtt = expiredAfter = 0;
    }
    void start(const Robot& r, const World& w, const Layout& layout, uint64_t generation,
               double now) {
        stop();
        epoch = generation;
        robot = &r;
        world = &w;
        binding = wire::bindLine(r, w, generation, layout);
        requested = 0;
        seq = received = 0;
        last.clear();
        plugin = newton = false;
        rtt = 0;
        fd = ::socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
        if (fd < 0 || fcntl(fd, F_SETFL, O_NONBLOCK) < 0) {
            stop(Phase::Lost);
            return;
        }
        int one = 1;
        setsockopt(fd, IPPROTO_TCP, TCP_NODELAY, &one, sizeof(one));
#ifdef SO_NOSIGPIPE
        setsockopt(fd, SOL_SOCKET, SO_NOSIGPIPE, &one, sizeof(one));
#endif
        sockaddr_in a{};
        a.sin_family = AF_INET;
        a.sin_port = htons(wire::port);
        a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
        if (::connect(fd, reinterpret_cast<sockaddr*>(&a), sizeof(a)) < 0 && errno != EINPROGRESS) {
            stop(Phase::Lost);
            return;
        }
        phase = Phase::Opening;
        sentAt = now;
    }
    bool update(double now, int& budget, int active, bool policy, const Command& command,
                const BodyInput& body = BodyInput{}) {
        if (fd < 0)
            return false;
        if (now < sentAt || now - sentAt > (phase == Phase::Connected ? wire::lease
                                            : phase == Phase::Opening ? 2.
                                                                      : 120.)) {
            const double age = now - sentAt;
            stop(Phase::Lost);
            expiredAfter = age;
            return false;
        }
        const bool firstPoll = queuedLastTick;
        queuedLastTick = false;
        bool fresh = false;
        if (phase == Phase::Opening) {
            pollfd p{fd, POLLOUT, 0};
            if (::poll(&p, 1, 0) <= 0)
                return false;
            int error{};
            socklen_t n = sizeof(error);
            if (getsockopt(fd, SOL_SOCKET, SO_ERROR, &error, &n) != 0 || error) {
                stop(Phase::Lost);
                return false;
            }
            phase = Phase::Loading;
            queue(binding, now);
        }
        if (waiting && out.empty()) {
            char buffer[wire::maxLine];
            auto n = ::recv(fd, buffer, sizeof(buffer), 0);
            if (n == 0 || (n < 0 && !retry())) {
                stop(Phase::Lost);
                return false;
            }
            if (n > 0) {
                in.append(buffer, size_t(n));
                auto eol = in.find('\n');
                if (in.size() > wire::maxLine || in.find('\0') != std::string::npos ||
                    (eol != std::string::npos && eol + 1 != in.size())) {
                    stop(Phase::Rejected);
                    return false;
                }
                if (eol != std::string::npos) {
                    in.pop_back();
                    if (phase == Phase::Loading) {
                        if (!wire::accept(in.c_str(), *robot, *world, epoch, plugin, newton)) {
                            stop(Phase::Mismatch);
                            return false;
                        }
                        if (policy && !plugin) {
                            stop(Phase::Mismatch);
                            return false;
                        }
                        phase = Phase::Connected;
                    } else {
                        const auto before = last.step;
                        if (!wire::snapshot(in.c_str(), *robot, *world, epoch, seq, requested,
                                            last)) {
                            stop(Phase::Rejected);
                            return false;
                        }
                        received = seq;
                        fresh = true;
                        rtt = now - sentAt;
                        window.acknowledge(int(last.step - before), rtt, firstPoll);
                    }
                    in.clear();
                    waiting = false;
                }
            }
        }
        if (!waiting && phase == Phase::Connected) {
            ++seq;
            int steps = seq == 1 ? 0 : window.next(budget);
            requested = last.step + uint64_t(steps);
            budget -= steps;
            if (policy && !plugin) {
                stop(Phase::Mismatch);
                return false;
            }
            queue(wire::commandLine(*robot, epoch, seq, steps, active, policy, command, body), now);
        }
        if (!out.empty()) {
#ifdef MSG_NOSIGNAL
            constexpr int flags = MSG_NOSIGNAL;
#else
            constexpr int flags = 0;
#endif
            auto n = ::send(fd, out.data(), out.size(), flags);
            if (n > 0)
                out.erase(0, size_t(n));
            else if (n == 0 || !retry())
                stop(Phase::Lost);
        }
        return fresh;
    }

  private:
    int fd = -1;
    const Robot* robot = nullptr;
    const World* world = nullptr;
    uint64_t requested = 0;
    std::string binding, out, in;
    bool waiting = false, queuedLastTick = false;
    double sentAt = 0;
    static bool retry() { return errno == EAGAIN || errno == EWOULDBLOCK || errno == EINTR; }
    void queue(std::string s, double now) {
        out = std::move(s);
        sentAt = now;
        waiting = true;
        queuedLastTick = true;
    }
    void closeSocket() {
        if (fd >= 0)
            ::close(fd);
        fd = -1;
    }
};
} // namespace pr
