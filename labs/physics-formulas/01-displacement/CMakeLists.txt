add_executable(displacement src/main.cpp)
target_include_directories(displacement PRIVATE include)
target_link_libraries(displacement PRIVATE Boost::headers)

add_executable(test_displacement tests/test_displacement.cpp)
target_include_directories(test_displacement PRIVATE include)
target_compile_definitions(test_displacement PRIVATE BOOST_TEST_DYN_LINK)
target_link_libraries(test_displacement PRIVATE Boost::headers Boost::unit_test_framework)
add_test(NAME displacement COMMAND test_displacement)
