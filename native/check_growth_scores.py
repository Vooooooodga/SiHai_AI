"""Recompute every valid local score in C++ and the independent Python reader."""
from itertools import product
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from read_growth243 import score

SOURCE = r'''
#include "local_growth.hpp"
#include <cstdio>
using namespace sihai::growth;
int main() {
    for (unsigned s : {0u,1u})
        for (unsigned a=1; a<=31; ++a)
            for (unsigned b=0; b<=31; ++b)
                for (unsigned t=0; t<=15; ++t)
                    for (unsigned p=0; p<=7; ++p) {
                        View v{a,b,t};
                        const bool route=t==8 && b>=1 && b<=2;
                        if (v.valid()!=(t<8 || route)) return 2;
                        if (!v.valid()) continue;
                        if (!(s ? Survey::accepts(v) : Outpost::accepts(v))) continue;
                        std::printf("%u %u %u %u %u %d\n",s,a,b,t,p,
                                    s ? Survey::value(v,p) : Outpost::value(v,p));
                    }
}
'''

def check():
    with TemporaryDirectory() as tmp:
        exe = Path(tmp) / "scores"
        subprocess.run(["c++", "-std=c++20", "-Wall", "-Wextra", "-Werror",
                        "-I", str(HERE), "-x", "c++", "-", "-o", str(exe)],
                       input=SOURCE, text=True, check=True)
        rows = iter(subprocess.check_output([str(exe)], text=True).splitlines())
        n = 0
        for survey in (0, 1):
            for args in product(range(1,32), range(32), range(4 if survey else 9), range(8)):
                if args[2]==8 and args[1] not in (1,2):
                    continue
                expected = (survey, *args, score(survey, *args))
                actual = tuple(map(int, next(rows, "").split()))
                if expected != actual:
                    raise AssertionError((expected, actual))
                n += 1
        if n != 95728 or next(rows, None) is not None:
            raise AssertionError("unexpected score coverage")
        print(f"{n} local scores agree, including every valid survey and outpost input.")

if __name__ == "__main__":
    check()
