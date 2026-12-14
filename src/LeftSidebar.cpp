#include "LeftSidebar.h"

#include <QComboBox>
#include <QLabel>
#include <QLineEdit>
#include <QPalette>
#include <QVBoxLayout>
#include <QVariant>
#include <boost/multiprecision/cpp_int.hpp>

using boost::multiprecision::cpp_int;

LeftSidebar::LeftSidebar(const QPalette &palette, QWidget *parent)
    : QWidget(parent) {
  setAutoFillBackground(true);
  setPalette(palette);

  setupUi();
}

void LeftSidebar::setupUi() {
  auto layout = new QVBoxLayout(this);

  layout->addWidget(new QLabel("Модуль p и старт K"));

  auto dropdown = new QComboBox(this);

  dropdown->addItem("16777213 (24 бит, 4k+1 — оптимум)", 16777213);
  dropdown->addItem("10007 (среднее, 4k+3)", 10007);
  dropdown->addItem("100003 (100 тыс., 4k+3)", 100003);
  dropdown->addItem("1073741827 (30 бит, 4k+3)", 1073741827);
  dropdown->addItem("1099511627689 (40 бит, 2^40-87)", 1099511627689LL);

  auto field = new QLineEdit(this);

  connect(dropdown, &QComboBox::currentIndexChanged, this,
          [dropdown, field](int index) {
            auto value = dropdown->itemData(index).toString();
            field->setText(value);
          });

  cpp_int m = (cpp_int(1) << 127) - 1;
  cpp_int c = (cpp_int(1) << 255) - 19;

  dropdown->addItem("2^127 - 1 (число Мерсенна, 127 бит)",
                    QVariant::fromValue(QString::fromStdString(m.str())));
  dropdown->addItem("2^255 - 19 (Curve25519, 255 бит)",
                    QVariant::fromValue(QString::fromStdString(c.str())));

  layout->addWidget(dropdown);
  layout->addWidget(field);

  layout->addStretch();
}
