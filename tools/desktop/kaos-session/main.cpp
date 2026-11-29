#include <KConfigGroup>
#include <KLocalizedString>
#include <KSharedConfig>

#include <QApplication>
#include <QLabel>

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
        QStringLiteral("Greeting"), QStringLiteral("KAOS session is running"));

    QLabel window(i18n("KAOS session") + QStringLiteral("\n\n") + greeting);
    window.setWindowTitle(i18n("KAOS"));
    window.setAlignment(Qt::AlignCenter);
    window.resize(480, 180);
    window.show();

    return app.exec();
}
