add_executable(position src/main.cpp)
target_include_directories(position PRIVATE include)
target_link_libraries(position PRIVATE Boost::headers)

add_executable(test_position tests/test_position.cpp)
target_include_directories(test_position PRIVATE include)
target_compile_definitions(test_position PRIVATE BOOST_TEST_DYN_LINK)
target_link_libraries(test_position PRIVATE Boost::headers Boost::unit_test_framework)
add_test(NAME position COMMAND test_position)

# The type claim made in the article, checked at configure time.
foreach(case CONTROL ADD_TWO_POSITIONS)
  try_compile(built_${case} ${CMAKE_CURRENT_BINARY_DIR}/nc_${case}
    SOURCES ${CMAKE_CURRENT_SOURCE_DIR}/tests/must_not_compile.cpp
    COMPILE_DEFINITIONS -D${case}
    CMAKE_FLAGS "-DINCLUDE_DIRECTORIES=${CMAKE_CURRENT_SOURCE_DIR}/include;${Boost_INCLUDE_DIRS}"
    CXX_STANDARD 20 CXX_STANDARD_REQUIRED ON)
endforeach()
if(NOT built_CONTROL OR built_ADD_TWO_POSITIONS)
  message(FATAL_ERROR "position types: control=${built_CONTROL} sum=${built_ADD_TWO_POSITIONS}")
endif()
