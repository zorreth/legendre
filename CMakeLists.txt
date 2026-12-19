cmake_minimum_required(VERSION 3.16)

project(Legendre)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

find_package(Qt6 REQUIRED COMPONENTS Widgets Charts)
find_package(Boost CONFIG REQUIRED)

qt_standard_project_setup()

qt_add_executable(${PROJECT_NAME}
  src/main.cpp
  src/ui/MainWindow.h
  src/ui/MainWindow.cpp
  src/ui/LeftSidebar.h
  src/ui/LeftSidebar.cpp
  src/ui/Chart.h
  src/ui/Chart.cpp
  src/ui/RightSidebar.h
  src/ui/RightSidebar.cpp
  src/math/PrimeUtils.h
  src/math/PrimeUtils.cpp
  src/math/RandomUtils.h
  src/math/RandomUtils.cpp
)

target_link_libraries(${PROJECT_NAME} PRIVATE
  Qt6::Widgets
  Qt6::Charts
  Boost::headers
)
