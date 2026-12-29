#pragma once

// Shared by the two explicit C++ command candidates and the separately
// compiled one-shot domestic planner. Never linked to the player package.
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <crt_externs.h>
#include <fcntl.h>
#include <mach-o/loader.h>
#include <sys/stat.h>
#include <unistd.h>

#if !defined(__APPLE__) || !defined(__aarch64__) || defined(__arm64e__)
#error Unsupported trial target
#endif

namespace sihai::trial {
using Word = std::uint32_t;
using Address = std::uintptr_t;

inline Address localImage() noexcept {
    constexpr std::uint8_t id[] = {
        0x71,0x87,0x79,0x1d,0x52,0x27,0x3b,0x7c,
        0xa4,0xd1,0xe3,0x97,0x60,0xed,0x1d,0xa2
    };
    // In a process with a startup library, image index zero can be that
    // library. Ask the runtime for the executable, then validate it here
    // independently of the host module's own selection.
    const auto* h = _NSGetMachExecuteHeader();
    if (!h || h->magic != MH_MAGIC_64 || h->cputype != CPU_TYPE_ARM64 ||
        h->filetype != MH_EXECUTE || !h->ncmds || h->sizeofcmds > 16u * 1024u * 1024u ||
        h->ncmds > h->sizeofcmds / sizeof(load_command)) return 0;
    const auto* p = reinterpret_cast<const std::byte*>(h + 1);
    auto left = h->sizeofcmds;
    bool verified = false;
    for (Word i = 0; i < h->ncmds; ++i) {
        if (left < sizeof(load_command)) return 0;
        const auto* c = reinterpret_cast<const load_command*>(p);
        if (c->cmdsize < sizeof(*c) || c->cmdsize > left || (c->cmdsize & 7u)) return 0;
        if (c->cmd == LC_UUID) {
            if (verified || c->cmdsize != sizeof(uuid_command)) return 0;
            const auto* u = reinterpret_cast<const uuid_command*>(p);
            if (std::memcmp(u->uuid, id, sizeof(id)) != 0) return 0;
            verified = true;
        }
        left -= c->cmdsize;
        p += c->cmdsize;
    }
    return verified && left == 0 ? reinterpret_cast<Address>(h) : 0;
}

// One non-reusable permission per isolated trial, even on reload or
// an ambiguous return. No personal profile lookup. Never remove a marker.
inline bool consume(int directory) noexcept {
    struct stat s{};
    if (directory < 0 || fstat(directory, &s) || !S_ISDIR(s.st_mode) ||
        s.st_uid != geteuid() || (s.st_mode & 0077) != 0) return false;
    const int fd = openat(directory, "sihai-reinforcement.spent",
                          O_CREAT | O_EXCL | O_NOFOLLOW | O_WRONLY | O_CLOEXEC, 0600);
    if (fd == -1) return false;
    const bool ok = fsync(fd) == 0;
    return close(fd) == 0 && ok && fsync(directory) == 0;
}

} // namespace sihai::trial
