#pragma once

#include <QWidget>

class Chart : public QWidget {
  Q_OBJECT

public:
  explicit Chart(QWidget *parent = nullptr);

private:
  void setupUi();
};
