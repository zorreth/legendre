#include "RightSidebar.h"

#include <QLabel>
#include <QPalette>
#include <QVBoxLayout>

RightSidebar::RightSidebar(const QPalette &palette, QWidget *parent)
    : QWidget(parent) {
  setAutoFillBackground(true);
  setPalette(palette);

  setupUi();
}

void RightSidebar::setupUi() {
  auto layout = new QVBoxLayout(this);

  layout->addWidget(new QLabel("Right sidebar"));
  layout->addStretch();
}
