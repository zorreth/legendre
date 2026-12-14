#pragma once

#include <QPalette>
#include <QWidget>

class LeftSidebar : public QWidget {
  Q_OBJECT

public:
  explicit LeftSidebar(const QPalette &palette, QWidget *parent = nullptr);

private:
  void setupUi();
};
