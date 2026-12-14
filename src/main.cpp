#include <QApplication>
#include <QPushButton>
#include <QVBoxLayout>
#include <QWidget>

int main(int argc, char *argv[]) {
  QApplication app(argc, argv);

  QWidget window;
  window.resize(320, 240);
  window.setWindowTitle("Legendre Qt");

  auto *layout = new QVBoxLayout(&window);

  auto *button = new QPushButton("Test");
  layout->addWidget(button);

  window.show();

  return app.exec();
}
