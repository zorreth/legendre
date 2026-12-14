cmake_minimum_required(VERSION 3.16)

project(Legendre)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

find_package(Qt6 REQUIRED COMPONENTS Widgets)

qt_standard_project_setup()

qt_add_executable(Legendre
  src/main.cpp
  src/MainWindow.h
  src/MainWindow.cpp
)

target_link_libraries(Legendre PRIVATE Qt6::Widgets)
