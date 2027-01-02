add_executable(acceleration src/main.cpp)
target_include_directories(acceleration PRIVATE include)
target_link_libraries(acceleration PRIVATE Boost::headers)

add_executable(test_acceleration tests/test_acceleration.cpp)
target_include_directories(test_acceleration PRIVATE include)
target_compile_definitions(test_acceleration PRIVATE BOOST_TEST_DYN_LINK)
target_link_libraries(test_acceleration PRIVATE Boost::headers Boost::unit_test_framework)
add_test(NAME acceleration COMMAND test_acceleration)
