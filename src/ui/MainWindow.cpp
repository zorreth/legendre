#include "MainWindow.h"
#include "Chart.h"
#include "LeftSidebar.h"
#include "RightSidebar.h"

#include <QHBoxLayout>
#include <QWidget>

MainWindow::MainWindow(QWidget *parent) : QMainWindow(parent) {
  resize(1200, 800);

  auto centralPalette = QPalette();
  centralPalette.setColor(QPalette::Window, "#0f172a");

  auto sidebarPalette = QPalette();
  sidebarPalette.setColor(QPalette::Window, "#1e293b");

  auto centralWidget = new QWidget(this);
  centralWidget->setAutoFillBackground(true);
  centralWidget->setPalette(centralPalette);

  auto mainLayout = new QHBoxLayout(centralWidget);
  mainLayout->setContentsMargins(0, 0, 0, 0);

  auto leftSidebar = new LeftSidebar(sidebarPalette);
  auto chart = new Chart();
  auto rightSidebar = new RightSidebar(sidebarPalette);

  mainLayout->addWidget(leftSidebar);
  mainLayout->addWidget(chart, 1);
  mainLayout->addWidget(rightSidebar);

  setCentralWidget(centralWidget);
}
