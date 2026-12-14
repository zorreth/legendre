#include "MainWindow.h"

#include <QHBoxLayout>
#include <QLabel>
#include <QVBoxLayout>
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

  auto leftSidebar = new QWidget;
  leftSidebar->setAutoFillBackground(true);
  leftSidebar->setPalette(sidebarPalette);

  auto leftLayout = new QVBoxLayout(leftSidebar);

  leftLayout->addWidget(new QLabel("Left sidebar"));
  leftLayout->addStretch();

  auto graph = new QWidget;

  auto rightSidebar = new QWidget;
  rightSidebar->setAutoFillBackground(true);
  rightSidebar->setPalette(sidebarPalette);

  auto rightLayout = new QVBoxLayout(rightSidebar);

  rightLayout->addWidget(new QLabel("Right sidebar"));
  rightLayout->addStretch();

  mainLayout->addWidget(leftSidebar);
  mainLayout->addWidget(graph, 1);
  mainLayout->addWidget(rightSidebar);

  setCentralWidget(centralWidget);
}
