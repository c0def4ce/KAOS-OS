#include <KConfigGroup>
#include <KLocalizedString>
#include <KSharedConfig>

#include <QAction>
#include <QApplication>
#include <QCheckBox>
#include <QDateTime>
#include <QDBusConnection>
#include <QDBusInterface>
#include <QDBusMessage>
#include <QScreen>
#include <QDBusReply>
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
#include <QVariantList>
#include <QVBoxLayout>
#include <QWidget>

#include <cstdio>

namespace {
constexpr char kLogin1Service[] = "org.freedesktop.login1";
constexpr char kLogin1Path[] = "/org/freedesktop/login1";
constexpr char kLogin1Interface[] = "org.freedesktop.login1.Manager";

// All privileged session actions go through logind. A missing or failed call is
// reported to the user instead of pretending that the action happened.
bool requestLogin1(
    const QString &method, const QVariantList &arguments, QString &detail)
{
    const QDBusConnection bus = QDBusConnection::systemBus();
    if (!bus.isConnected()) {
        detail = i18n("Session manager unavailable.");
        return false;
    }

    QDBusInterface manager(
        QString::fromLatin1(kLogin1Service), QString::fromLatin1(kLogin1Path),
        QString::fromLatin1(kLogin1Interface), bus);
    if (!manager.isValid()) {
        detail = i18n("Session manager unavailable.");
        return false;
    }

    // callWithArgumentList preserves logind's exact signatures: Lock takes no
    // argument, TerminateSession takes a session id, and Reboot/PowerOff take a
    // single boolean. Passing the QVariantList to call() would send it as one
    // array-of-variants argument and be rejected by logind.
    const QDBusMessage replyMessage =
        manager.callWithArgumentList(QDBus::Block, method, arguments);
    const QDBusReply<void> reply(replyMessage);
    if (!reply.isValid()) {
        detail = reply.error().message();
        return false;
    }
    return true;
}
} // namespace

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

    if (app.arguments().contains(QStringLiteral("--print-session-actions"))) {
        std::printf(
            "service=%s\ninterface=%s\n"
            "lock=Lock\nlogout=TerminateSession\n"
            "restart=Reboot\nshutdown=PowerOff\n",
            kLogin1Service, kLogin1Interface);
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

    auto reportSessionAction =
        [tray, &window](const QString &label, bool ok, const QString &detail) {
            const QString message = ok
                ? i18n("%1 requested.").arg(label)
                : i18n("%1 failed: %2.").arg(label, detail);
            tray->showMessage(i18n("KAOS"), message);
            window.statusBar()->showMessage(message);
        };
    auto requestSessionAction = [&reportSessionAction](
                                    const QString &label, const QString &method,
                                    const QVariantList &arguments) {
        QString detail;
        const bool ok = requestLogin1(method, arguments, detail);
        reportSessionAction(label, ok, ok ? QString() : detail);
    };

    auto *sessionMenu = new QMenu(panel);
    sessionMenu->addAction(i18n("Settings..."), openSettings);
    sessionMenu->addSeparator();
    sessionMenu->addAction(i18n("Lock session"), [&requestSessionAction]() {
        requestSessionAction(i18n("Lock session"), QStringLiteral("Lock"), {});
    });
    sessionMenu->addAction(i18n("Log out"), [&reportSessionAction]() {
        const QString sessionId = qEnvironmentVariable("XDG_SESSION_ID");
        if (sessionId.isEmpty()) {
            reportSessionAction(i18n("Log out"), false,
                i18n("Log out requires a logind session."));
            return;
        }
        QString detail;
        const bool ok = requestLogin1(
            QStringLiteral("TerminateSession"), QVariantList{QVariant(sessionId)},
            detail);
        reportSessionAction(i18n("Log out"), ok, ok ? QString() : detail);
    });
    sessionMenu->addAction(i18n("Restart..."), [&requestSessionAction]() {
        requestSessionAction(i18n("Restart..."), QStringLiteral("Reboot"),
            QVariantList{QVariant(true)});
    });
    sessionMenu->addAction(i18n("Shut down..."), [&requestSessionAction]() {
        requestSessionAction(i18n("Shut down..."), QStringLiteral("PowerOff"),
            QVariantList{QVariant(true)});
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
    window.statusBar()->showMessage(i18n("Press Ctrl+Q to exit."));

    auto *quit = new QShortcut(QKeySequence::Quit, &window);
    QObject::connect(quit, &QShortcut::activated, &app, &QApplication::quit);

    window.setWindowState(Qt::WindowFullScreen);
    if (const auto *screen = QApplication::primaryScreen()) {
        window.setGeometry(screen->geometry());
    }
    window.show();
    return app.exec();
}
