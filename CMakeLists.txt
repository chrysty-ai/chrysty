# C and C++ on a computer (Linux, Mac, Windows). Arduino takes this same folder as a library, for the ESP32 chips.
#
#   add_subdirectory(chrysty)
#   target_link_libraries(robot PRIVATE chrysty)
cmake_minimum_required(VERSION 3.10)
project(chrysty VERSION 1.0.2 LANGUAGES C)

find_package(Threads REQUIRED)
add_library(chrysty STATIC src/chrysty.c)
target_include_directories(chrysty PUBLIC src)
set_target_properties(chrysty PROPERTIES C_STANDARD 99 POSITION_INDEPENDENT_CODE ON)
target_link_libraries(chrysty PUBLIC Threads::Threads ${CMAKE_DL_LIBS})
if(WIN32)
  target_link_libraries(chrysty PUBLIC ws2_32)
endif()

# On its own: the examples, and the tests' robot.
if(CMAKE_SOURCE_DIR STREQUAL PROJECT_SOURCE_DIR)
  enable_language(CXX)
  add_executable(home-robot-c examples/home_robot.c)
  add_executable(home-robot-cpp examples/home_robot.cpp)
  add_executable(robot test/robot.cpp)
  foreach(program home-robot-c home-robot-cpp robot)
    target_link_libraries(${program} PRIVATE chrysty)
    set_target_properties(${program} PROPERTIES CXX_STANDARD 11 CXX_STANDARD_REQUIRED ON)
  endforeach()
endif()
