// CMake compiles this twice: the control must build, the sum of two positions must not.
#include "position.hpp"
int main() {
    const lift::Position a = lift::at(1), b = lift::at(2);
#ifdef ADD_TWO_POSITIONS
    auto sum = a + b;
    return sum.value() > 0;
#else
    return (b - a).value() > 0 ? 0 : 1;
#endif
}
