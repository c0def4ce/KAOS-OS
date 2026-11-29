#include <KConfigGroup>
#include <KLocalizedString>
#include <KSharedConfig>

#include <QApplication>
#include <QKeySequence>
#include <QLabel>
#include <QMainWindow>
#include <QShortcut>
#include <QStatusBar>

#include <cstdio>

int main(int argc, char **argv)
{
    QApplication app(argc, argv);
    app.setApplicationName(QStringLiteral("kaos-session"));
    app.setOrganizationName(QStringLiteral("KAOS"));
    KLocalizedString::setApplicationDomain("kaos-session");

    KConfigGroup config(
        KSharedConfig::openConfig(QStringLiteral("kaossessionrc")),
        QStringLiteral("General"));
    const QString greeting = config.readEntry(
        QStringLiteral("Greeting"), i18n("KAOS session is running"));

    if (app.arguments().contains(QStringLiteral("--print-status"))) {
        std::printf("%s\n", greeting.toUtf8().constData());
        return 0;
    }

    auto *label = new QLabel(i18n("KAOS session") + QStringLiteral("\n\n") + greeting);
    label->setAlignment(Qt::AlignCenter);
    label->setWordWrap(true);
    label->setFocusPolicy(Qt::StrongFocus);
    label->setAccessibleName(i18n("KAOS session status"));
    label->setAccessibleDescription(i18n("Shows the current KAOS session state."));

    QMainWindow window;
    window.setCentralWidget(label);
    window.setWindowTitle(i18n("KAOS"));
    window.resize(480, 180);
    window.statusBar()->showMessage(i18n("Press Ctrl+Q to exit."));

    auto *quit = new QShortcut(QKeySequence::Quit, &window);
    QObject::connect(quit, &QShortcut::activated, &app, &QApplication::quit);

    window.show();
    return app.exec();
}
