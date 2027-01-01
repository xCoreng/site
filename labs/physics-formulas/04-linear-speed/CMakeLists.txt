find_package(Boost ${FORMULAS_BOOST_VERSION} EXACT REQUIRED COMPONENTS iostreams)

add_executable(linear_speed src/main.cpp)
target_include_directories(linear_speed PRIVATE include)
target_link_libraries(linear_speed PRIVATE Boost::headers Boost::iostreams)

add_executable(test_linear_speed tests/test_linear_speed.cpp)
target_include_directories(test_linear_speed PRIVATE include)
target_compile_definitions(test_linear_speed PRIVATE BOOST_TEST_DYN_LINK)
target_link_libraries(test_linear_speed PRIVATE Boost::headers Boost::iostreams Boost::unit_test_framework)
add_test(NAME linear_speed COMMAND test_linear_speed)
