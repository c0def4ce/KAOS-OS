#include <KConfigGroup>
#include <KLocalizedString>
#include <KSharedConfig>

#include <QAction>
#include <QApplication>
#include <QCheckBox>
#include <QDateTime>
#include <QDialog>
#include <QDialogButtonBox>
#include <QFormLayout>
#include <QIcon>
#include <QLabel>
#include <QLineEdit>
#include <QMainWindow>
#include <QMenu>
#include <QProcess>
#include <QPushButton>
#include <QShortcut>
#include <QStyle>
#include <QStatusBar>
#include <QSystemTrayIcon>
#include <QTimer>
#include <QToolBar>
#include <QVBoxLayout>
#include <QWidget>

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
    QString greeting = config.readEntry(
        QStringLiteral("Greeting"), i18n("KAOS session is running"));
    bool showClock = config.readEntry(QStringLiteral("ShowClock"), true);

    if (app.arguments().contains(QStringLiteral("--print-status"))) {
        std::printf("%s\n", greeting.toUtf8().constData());
        return 0;
    }

    QMainWindow window;
    window.setWindowTitle(i18n("KAOS"));

    const QIcon trayIcon = QIcon::fromTheme(
        QStringLiteral("kaos"), QApplication::style()->standardIcon(QStyle::SP_ComputerIcon));
    auto *tray = new QSystemTrayIcon(trayIcon, &app);
    tray->setToolTip(i18n("KAOS session"));
    tray->show();

    auto *panel = new QToolBar(i18n("KAOS panel"), &window);
    panel->setMovable(false);
    panel->setToolButtonStyle(Qt::ToolButtonTextOnly);

    auto *launcherMenu = new QMenu(panel);
    auto launchApp = [&window](const QString &label, const QString &command) {
        if (QProcess::startDetached(command, {})) {
            window.statusBar()->showMessage(i18n("Started %1.").arg(label));
        } else {
            window.statusBar()->showMessage(i18n("Could not start %1.").arg(label));
        }
    };
    launcherMenu->addAction(i18n("KAOS settings"), [&launchApp]() {
        launchApp(i18n("KAOS settings"), QStringLiteral("kaos-settings"));
    });
    launcherMenu->addAction(i18n("KAOS AI chat"), [&launchApp]() {
        launchApp(i18n("KAOS AI chat"), QStringLiteral("kaos-ai-chat"));
    });
    launcherMenu->addAction(i18n("KAOS terminal"), [&launchApp]() {
        launchApp(i18n("KAOS terminal"), QStringLiteral("kaos-terminal"));
    });
    launcherMenu->addAction(i18n("KAOS files"), [&launchApp]() {
        launchApp(i18n("KAOS files"), QStringLiteral("kaos-files"));
    });

    auto *launcherButton = new QPushButton(i18n("Launcher"), panel);
    launcherButton->setMenu(launcherMenu);
    panel->addWidget(launcherButton);

    auto *clockLabel = new QLabel(panel);
    clockLabel->setAccessibleName(i18n("Session clock"));
    auto refreshClock = [clockLabel]() {
        clockLabel->setText(
            QDateTime::currentDateTime().toString(QStringLiteral("hh:mm")));
    };
    auto *clockTimer = new QTimer(&window);
    QObject::connect(clockTimer, &QTimer::timeout, clockLabel, refreshClock);
    if (showClock) {
        refreshClock();
        clockTimer->start(1000);
    } else {
        clockLabel->hide();
    }
    panel->addWidget(clockLabel);

    auto *notificationMenu = new QMenu(panel);
    QAction *emptyNotifications = notificationMenu->addAction(i18n("No new notifications"));
    emptyNotifications->setEnabled(false);
    notificationMenu->addSeparator();
    notificationMenu->addAction(i18n("Test notification"), [tray, &window]() {
        tray->showMessage(i18n("KAOS"), i18n("New KAOS notification."));
        window.statusBar()->showMessage(i18n("Notification sent."));
    });
    auto *notificationButton = new QPushButton(i18n("Notifications"), panel);
    notificationButton->setMenu(notificationMenu);
    panel->addWidget(notificationButton);

    QLabel *statusLabel = nullptr;

    auto openSettings = [&]() {
        QDialog dialog(&window);
        dialog.setWindowTitle(i18n("Session settings"));

        auto *greetingEdit = new QLineEdit(greeting, &dialog);
        auto *clockCheck = new QCheckBox(i18n("Show clock"), &dialog);
        clockCheck->setChecked(showClock);

        auto *form = new QFormLayout(&dialog);
        form->addRow(i18n("Greeting"), greetingEdit);
        form->addRow(QString(), clockCheck);

        auto *buttons = new QDialogButtonBox(
            QDialogButtonBox::Ok | QDialogButtonBox::Cancel, &dialog);
        QObject::connect(buttons, &QDialogButtonBox::accepted, &dialog, &QDialog::accept);
        QObject::connect(buttons, &QDialogButtonBox::rejected, &dialog, &QDialog::reject);
        form->addRow(buttons);

        if (dialog.exec() != QDialog::Accepted) {
            return;
        }

        greeting = greetingEdit->text();
        showClock = clockCheck->isChecked();
        config.writeEntry(QStringLiteral("Greeting"), greeting);
        config.writeEntry(QStringLiteral("ShowClock"), showClock);
        config.sync();
        statusLabel->setText(i18n("KAOS session") + QStringLiteral("\n\n") + greeting);
        clockLabel->setVisible(showClock);
        if (showClock) {
            refreshClock();
            clockTimer->start();
        } else {
            clockTimer->stop();
        }
        window.statusBar()->showMessage(i18n("Settings updated."));
    };

    auto *sessionMenu = new QMenu(panel);
    sessionMenu->addAction(i18n("Settings..."), openSettings);
    sessionMenu->addSeparator();
    sessionMenu->addAction(i18n("Lock session"), [tray, &window]() {
        tray->showMessage(i18n("KAOS"), i18n("Session locked."));
        window.statusBar()->showMessage(i18n("Session locked."));
    });
    sessionMenu->addAction(i18n("Log out"), &app, &QApplication::quit);
    sessionMenu->addAction(i18n("Restart..."), [tray, &window]() {
        tray->showMessage(i18n("KAOS"), i18n("Restart requires a session manager."));
        window.statusBar()->showMessage(i18n("Restart requires a session manager."));
    });
    sessionMenu->addAction(i18n("Shut down..."), [tray, &window]() {
        tray->showMessage(i18n("KAOS"), i18n("Shutdown requires a session manager."));
        window.statusBar()->showMessage(i18n("Shutdown requires a session manager."));
    });
    auto *sessionButton = new QPushButton(i18n("Session"), panel);
    sessionButton->setMenu(sessionMenu);
    panel->addWidget(sessionButton);
    window.addToolBar(Qt::TopToolBarArea, panel);

    auto *central = new QWidget(&window);
    auto *layout = new QVBoxLayout(central);
    statusLabel = new QLabel(
        i18n("KAOS session") + QStringLiteral("\n\n") + greeting, central);
    statusLabel->setAlignment(Qt::AlignCenter);
    statusLabel->setWordWrap(true);
    statusLabel->setFocusPolicy(Qt::StrongFocus);
    statusLabel->setAccessibleName(i18n("KAOS session status"));
    statusLabel->setAccessibleDescription(i18n("Shows the current KAOS session state."));
    layout->addWidget(statusLabel);
    window.setCentralWidget(central);
    window.resize(640, 240);
    window.statusBar()->showMessage(i18n("Press Ctrl+Q to exit."));

    auto *quit = new QShortcut(QKeySequence::Quit, &window);
    QObject::connect(quit, &QShortcut::activated, &app, &QApplication::quit);

    window.show();
    return app.exec();
}
