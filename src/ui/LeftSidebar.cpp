#include "LeftSidebar.h"
#include "../math/PrimeUtils.h"
#include "../math/RandomUtils.h"

#include <QComboBox>
#include <QHBoxLayout>
#include <QLabel>
#include <QLineEdit>
#include <QPalette>
#include <QPushButton>
#include <QRegularExpression>
#include <QRegularExpressionValidator>
#include <QString>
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

void regenerateK(QLineEdit *kField, QLineEdit *pField) {
  auto p = cpp_int(pField->text().toStdString());

  if (p > 3)
    kField->setText(QString::fromStdString(randomBetween(1, p - 1).str()));
}

void LeftSidebar::setupUi() {
  auto layout = new QVBoxLayout(this);

  auto numbersRegex = QRegularExpression("^[0-9]+$");

  layout->addWidget(new QLabel("1. Модуль p и старт K"));

  auto pPresetDropdown = new QComboBox(this);

  pPresetDropdown->addItem("16777213 (24 бит, 4k+1 — оптимум)", 16777213);
  pPresetDropdown->addItem("10007 (среднее, 4k+3)", 10007);
  pPresetDropdown->addItem("100003 (100 тыс., 4k+3)", 100003);
  pPresetDropdown->addItem("1073741827 (30 бит, 4k+3)", 1073741827);
  pPresetDropdown->addItem("1099511627689 (40 бит, 2^40-87)", 1099511627689LL);

  auto pField = new QLineEdit(this);
  pField->setValidator(new QRegularExpressionValidator(numbersRegex, pField));
  pField->setText(pPresetDropdown->itemData(0).toString());

  connect(pPresetDropdown, &QComboBox::currentIndexChanged, this,
          [pPresetDropdown, pField](int index) {
            auto value = pPresetDropdown->itemData(index).toString();
            pField->setText(value);
          });

  cpp_int m = (cpp_int(1) << 127) - 1;
  cpp_int c = (cpp_int(1) << 255) - 19;

  pPresetDropdown->addItem(
      "2^127 - 1 (число Мерсенна, 127 бит)",
      QVariant::fromValue(QString::fromStdString(m.str())));
  pPresetDropdown->addItem(
      "2^255 - 19 (Curve25519, 255 бит)",
      QVariant::fromValue(QString::fromStdString(c.str())));

  auto pControls = new QHBoxLayout();

  auto pRandomDropdown = new QComboBox(this);
  pRandomDropdown->addItem("16", 16);
  pRandomDropdown->addItem("20", 20);
  pRandomDropdown->addItem("24", 24);
  pRandomDropdown->addItem("28", 28);
  pRandomDropdown->addItem("30", 30);
  pRandomDropdown->addItem("32", 32);
  pRandomDropdown->addItem("40", 40);
  pRandomDropdown->addItem("64", 64);
  pRandomDropdown->addItem("128", 128);

  auto kField = new QLineEdit(this);
  kField->setValidator(new QRegularExpressionValidator(numbersRegex, kField));
  kField->setText("1");

  auto randomPButton = new QPushButton(this);
  randomPButton->setText("Случайный p");
  connect(randomPButton, &QPushButton::pressed, this,
          [kField, pField, pRandomDropdown]() {
            unsigned bits = pRandomDropdown->currentData().toUInt();
            cpp_int p = randomPrime(bits);
            pField->setText(QString::fromStdString(p.str()));

            regenerateK(kField, pField);
          });

  auto decreasePButton = new QPushButton(this);
  decreasePButton->setText("<- p");
  connect(decreasePButton, &QPushButton::pressed, this, [pField]() {
    auto value = previousPrime(cpp_int(pField->text().toStdString()));
    pField->setText(QString::fromStdString(value.str()));
  });

  auto increasePButton = new QPushButton(this);
  increasePButton->setText("p ->");
  connect(increasePButton, &QPushButton::pressed, this, [pField]() {
    auto value = nextPrime(cpp_int(pField->text().toStdString()));
    pField->setText(QString::fromStdString(value.str()));
  });

  pControls->addWidget(pRandomDropdown);
  pControls->addWidget(randomPButton, 1);
  pControls->addWidget(decreasePButton);
  pControls->addWidget(increasePButton);

  auto kLabel = new QLabel("Секретный ключ K (старт):");

  auto kControls = new QHBoxLayout();

  auto randomKButton = new QPushButton(this);
  randomKButton->setText("Случайный K");
  connect(randomKButton, &QPushButton::pressed, this,
          [=]() { regenerateK(kField, pField); });

  auto k1Button = new QPushButton(this);
  k1Button->setText("K = 1 (весь круг)");
  connect(k1Button, &QPushButton::pressed, this,
          [kField]() { kField->setText("1"); });

  kControls->addWidget(randomKButton);
  kControls->addWidget(k1Button);

  auto stepsLabel = new QLabel("Число шагов N (до 2^40):");

  auto stepsField = new QLineEdit(this);
  stepsField->setText("1000");

  auto stepsControls = new QHBoxLayout();

  auto steps1kButton = new QPushButton(this);
  steps1kButton->setText("1k");
  connect(steps1kButton, &QPushButton::pressed, this,
          [stepsField]() { stepsField->setText("1000"); });

  auto steps100kButton = new QPushButton(this);
  steps100kButton->setText("100k");
  connect(steps100kButton, &QPushButton::pressed, this,
          [stepsField]() { stepsField->setText("100000"); });

  auto steps2p30Button = new QPushButton(this);
  steps2p30Button->setText("2**30");
  connect(steps2p30Button, &QPushButton::pressed, this,
          [stepsField]() { stepsField->setText("1073741824"); });

  auto steps2p40Button = new QPushButton(this);
  steps2p40Button->setText("2**40");
  connect(steps2p40Button, &QPushButton::pressed, this,
          [stepsField]() { stepsField->setText("1099511627776"); });

  auto stepsNeqpButton = new QPushButton(this);
  stepsNeqpButton->setText("N=P");
  connect(stepsNeqpButton, &QPushButton::pressed, this,
          [stepsField, pField]() { stepsField->setText(pField->text()); });

  stepsControls->addWidget(steps1kButton);
  stepsControls->addWidget(steps100kButton);
  stepsControls->addWidget(steps2p30Button);
  stepsControls->addWidget(steps2p40Button);
  stepsControls->addWidget(stepsNeqpButton);

  layout->addWidget(pPresetDropdown);
  layout->addWidget(pField);
  layout->addLayout(pControls);

  layout->addWidget(kLabel);
  layout->addWidget(kField);
  layout->addLayout(kControls);

  layout->addWidget(stepsLabel);
  layout->addWidget(stepsField);
  layout->addLayout(stepsControls);

  layout->addStretch();
}
