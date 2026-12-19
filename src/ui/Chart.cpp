#include "Chart.h"

#include <QChart>
#include <QChartView>
#include <QLineSeries>
#include <QPainter>
#include <QVBoxLayout>
#include <QValueAxis>

Chart::Chart(QWidget *parent) : QWidget(parent) { setupUi(); }

void Chart::setupUi() {
  auto series = new QLineSeries();

  auto chart = new QChart();
  chart->addSeries(series);

  chart->legend()->hide();
  chart->setTitle("Graph");

  // X axis
  auto axisX = new QValueAxis();
  axisX->setTitleText("X");
  axisX->setRange(0, 10);
  axisX->setTickCount(11);

  // Y axis
  auto axisY = new QValueAxis();
  axisY->setTitleText("Y");
  axisY->setRange(0, 10);
  axisY->setTickCount(11);

  chart->addAxis(axisX, Qt::AlignBottom);
  chart->addAxis(axisY, Qt::AlignLeft);

  series->attachAxis(axisX);
  series->attachAxis(axisY);

  // Chart view
  auto chartView = new QChartView(chart);
  chartView->setRenderHint(QPainter::Antialiasing);

  auto layout = new QVBoxLayout(this);
  layout->setContentsMargins(0, 0, 0, 0);
  layout->addWidget(chartView);
}
