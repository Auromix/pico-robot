#pragma once
#include "wire.hpp"
#include <fcntl.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <poll.h>
#include <sys/socket.h>
#include <unistd.h>

namespace pr {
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
    double rtt = 0;
    State last{};
    void stop(Phase reason = Phase::Local) {
        closeSocket();
        phase = reason;
        in.clear();
        out.clear();
        waiting = false;
        received = 0;
        plugin = newton = false;
        rtt = 0;
    }
    void start(const Robot& r, uint64_t generation, double now) {
        stop();
        epoch = generation;
        robot = &r;
        seq = received = 0;
        last = {};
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
    bool update(double now, Mode mode, int active, bool play, bool enabled, const Command& c) {
        if (fd < 0)
            return false;
        if (now < sentAt ||
            now - sentAt > (phase == Phase::Connected ? (mode == Mode::Demo ? 1. : wire::lease)
                            : phase == Phase::Opening ? 2.
                                                      : 120.)) {
            stop(Phase::Lost);
            return false;
        }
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
            queue(wire::bindLine(*robot, epoch), now);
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
                        if (!wire::accept(in.c_str(), *robot, epoch, plugin, newton)) {
                            stop(Phase::Mismatch);
                            return false;
                        }
                        if (mode == Mode::Host && !plugin) {
                            stop(Phase::Mismatch);
                            return false;
                        }
                        phase = Phase::Connected;
                    } else {
                        if (!wire::snapshot(in.c_str(), *robot, epoch, seq, last)) {
                            stop(Phase::Rejected);
                            return false;
                        }
                        received = seq;
                        fresh = true;
                        rtt = now - sentAt;
                    }
                    in.clear();
                    waiting = false;
                }
            }
        }
        if (!waiting && phase == Phase::Connected) {
            ++seq;
            queue(wire::commandLine(*robot, epoch, seq, mode, active, play,
                                    enabled && play && seq > 1, c),
                  now);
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
    std::string out, in;
    bool waiting = false;
    double sentAt = 0;
    static bool retry() { return errno == EAGAIN || errno == EWOULDBLOCK || errno == EINTR; }
    void queue(std::string s, double now) {
        out = std::move(s);
        sentAt = now;
        waiting = true;
    }
    void closeSocket() {
        if (fd >= 0)
            ::close(fd);
        fd = -1;
    }
};
} // namespace pr
