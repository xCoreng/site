# Companion lab of the series "38 physics and engineering formulas in C++" (xCoreng Technologies).
# One folder per article: add a new one with add_subdirectory() below.
cmake_minimum_required(VERSION 3.22)
project(physics_formulas LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()
add_compile_options(-Wall -Wextra -Wpedantic)

# Pinned: the version the published results were produced with (Ubuntu 24.04, libboost-all-dev).
# To try another version: cmake -DFORMULAS_BOOST_VERSION=1.8x (results may differ).
set(FORMULAS_BOOST_VERSION 1.83.0 CACHE STRING "Boost version to require")
find_package(Boost ${FORMULAS_BOOST_VERSION} EXACT REQUIRED COMPONENTS unit_test_framework)

enable_testing()
add_subdirectory(01-displacement)
add_subdirectory(02-position)
add_subdirectory(03-average-speed)
add_subdirectory(04-linear-speed)
add_subdirectory(05-acceleration)
