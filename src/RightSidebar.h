#pragma once

#include <QPalette>
#include <QWidget>

class RightSidebar : public QWidget {
  Q_OBJECT

public:
  explicit RightSidebar(const QPalette &palette, QWidget *parent = nullptr);

private:
  void setupUi();
};
