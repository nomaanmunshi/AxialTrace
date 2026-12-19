cmake_minimum_required(VERSION 3.16)
project(AxialTrace VERSION 1.0.0 LANGUAGES CXX)
if(POLICY CMP0135)
    cmake_policy(SET CMP0135 NEW)
endif()
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
add_library(axis src/axis.cpp)
target_include_directories(axis PUBLIC src)
add_library(replay src/replay.cpp)
target_include_directories(replay PUBLIC src)
add_executable(axialtrace src/main.cpp src/export.cpp)
target_link_libraries(axialtrace PRIVATE axis replay)
target_compile_definitions(axialtrace PRIVATE AXIALTRACE_VERSION="${PROJECT_VERSION}")

include(CTest)
if(BUILD_TESTING)
    include(FetchContent)
    set(BUILD_GMOCK OFF CACHE BOOL "Build GoogleMock")
    FetchContent_Declare(googletest
        URL https://codeload.github.com/google/googletest/tar.gz/refs/tags/v1.15.2
        URL_HASH SHA256=7b42b4d6ed48810c5362c265a17faebe90dc2373c885e5216439d37927f02926)
    FetchContent_MakeAvailable(googletest)
    add_executable(axis_tests tests/axis_test.cpp tests/replay_test.cpp)
    target_compile_definitions(axis_tests PRIVATE FIXTURE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures")
    target_link_libraries(axis_tests PRIVATE axis replay gtest_main)
    include(GoogleTest)
    gtest_discover_tests(axis_tests)
    find_package(Python3 COMPONENTS Interpreter)
    if(Python3_Interpreter_FOUND)
        add_test(NAME Viewer.Recordings
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/export_recordings.py
                --binary $<TARGET_FILE:axialtrace> --check)
        add_test(NAME Viewer.Integration
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tests/test_viewer.py
                $<TARGET_FILE:axialtrace>)
    endif()
    add_test(NAME Cli.Contract
        COMMAND ${CMAKE_COMMAND}
            -DPROGRAM=$<TARGET_FILE:axialtrace>
            -DFIXTURES=${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures
            -DEXAMPLES=${CMAKE_CURRENT_SOURCE_DIR}/examples
            -P ${CMAKE_CURRENT_SOURCE_DIR}/tests/cli.cmake)
    if(UNIX)
        add_test(NAME Demo.Walkthrough
            COMMAND ${CMAKE_COMMAND} -E env
                AXIALTRACE_BIN=$<TARGET_FILE:axialtrace>
                sh ${CMAKE_CURRENT_SOURCE_DIR}/tools/walkthrough.sh)
    endif()

    add_executable(fault_matrix experiments/fault_matrix.cpp)
    target_link_libraries(fault_matrix PRIVATE axis replay)
    add_test(NAME Experiment.FaultMatrix COMMAND fault_matrix)
    add_executable(period_probe experiments/period_probe.cpp)
    target_link_libraries(period_probe PRIVATE axis)
    add_test(NAME Experiment.PeriodProbe COMMAND period_probe)
    if(Python3_Interpreter_FOUND)
        add_test(NAME Experiment.ReplayMutations
            COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/experiments/mutate.py
                $<TARGET_FILE:axialtrace>)
    endif()
endif()
