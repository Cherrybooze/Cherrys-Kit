-- 2021-11-07

-- #############################################################################
-- ##                                                                         ##
-- ##  Language     : German (DE)                                             ##
-- ##  Locale       : DE                                                      ##
-- ##  Last updated : 09 aug 2012                                             ##
-- ##  Origin       : Translated                                              ##
-- ##  Author       : Maxeem of Muinin (DE)                                   ##
-- ##  Credits to Necrocrypt of Siochain (EN/EU) and skitey at Curse.         ##
-- ##                                                                         ##
-- #############################################################################










-- General
UMM_TITLE                           = "Ultimate Mail Mod 2";
UMM_PROMPT                          = "UltimateMailMod";
UMM_LOADED                          = " geladen.";

-- Slash settings
UMM_SLASH_HELP1                     = "Eingabehilfe:";
UMM_SLASH_HELP2                     = "/umm sound : Audio Warnung ein-/ausschalten."; 
UMM_SLASH_HELP3                     = "/umm reset : Setzt die Liste eigener Charaktere zurück.";
UMM_SLASH_AUDIODISABLED             = "Audio Warnung bei eingehender Post ist jetzt ausgeschaltet."; 
UMM_SLASH_AUDIOENABLED              = "Audio Warnung bei eingehender Post ist jetzt eingeschaltet."; 
UMM_SLASH_CHARSRESET                = "Liste der eigenen Charaktere wurde zurückgesetzt.";

-- New mail notify
UMM_NOTIFY_NEWMAILARRIVED           = "Du hast neue Post"; 
UMM_NOTIFY_TOOLTIP_TITLE            = "Neue Post"; 
UMM_NOTIFY_TOOLTIP_NEWMAIL          = "Auf dich wartet neue Post."; 
UMM_NOTIFY_TOOLTIP_NEWMAILS         = "Auf dich warten %d neue Briefe."; 
UMM_NOTIFY_TOOLTIP_MOVETIP          = "Shift+Right-mouse: Icon bewegen."; 

-- Menu tabs
UMM_MENU_TAB1                       = "Eingang";
UMM_MENU_TAB2                       = "Versenden";
UMM_MENU_TAB3                       = "Massenversand Gegenstände";

-- Tooltip specific
UMM_TOOLTIP_BOUND                   = "Gebunden";

-- Setting
UMM_SETTINGS_AUDIOWARNING           = "Sound                       Item-Mehrfachauswahl im Massenversand  [STRG oder CTRL] + [Item] anklicken";
UMM_RECIPES_NAME_PREFIX				= "Rezeptur";

-- Inbox
UMM_HELP_INBOX_LINE1                = "Du kannst mehrere Mails markieren:";
UMM_HELP_INBOX_LINE2                = "1) Gegenstand / Geld entnehmen"; -- release 4.0.8.2506
UMM_HELP_INBOX_LINE3                = "2) Mehrere Briefe zurückschicken.";
UMM_HELP_INBOX_LINE4                = "3) Mehrere Briefe löschen.";
UMM_HELP_INBOX_LINE5                = "Strg + Links-click um einen Brief zu markieren / entmarkieren.";
UMM_HELP_INBOX_RETURNTAGGED         = "Alle markierten Briefe zurückschicken.";
UMM_HELP_INBOX_DELETETAGGED         = "Alle markierten Briefe löschen.";

UMM_INBOX_LOADING                   = "Postfach wird geladen - Bitte warten...";
UMM_INBOX_EMPTY                     = "Dein Postfach ist leer.";

UMM_INBOX_BUTTON_TAGCHARS           = "Charaktere"; 
UMM_INBOX_BUTTON_TAGFRIENDS         = "Freunde"; 
UMM_INBOX_BUTTON_TAGGUILDIES        = "Gildenmitglieder"; 
UMM_INBOX_BUTTON_TAGOTHER           = "Andere"; 
UMM_INBOX_BUTTON_TAGEMPTY           = "Leer"; 
UMM_INBOX_BUTTON_TAKE               = "Entnehmen";
UMM_INBOX_BUTTON_RETURN             = "Zurückschicken";
UMM_INBOX_BUTTON_DELETE             = "Löschen";

UMM_INBOX_OPTION_1                  = "Alles.";
UMM_INBOX_OPTION_2                  = "Gegenstände.";
UMM_INBOX_OPTION_3                  = "Geld.";
UMM_INBOX_OPTION_4                  = "Diamanten.";

UMM_INBOX_CHECK_TOOLTIP				= "Tooltips anzeigen.";	-- release 5.0.1.2550
UMM_INBOX_CHECK_DELETEDONE          = "Briefe nach Entnahme löschen.";

UMM_INBOX_LABEL_MASSTAG             = "Mehrere Briefe markieren:"; 
UMM_INBOX_LABEL_TOTALMONEY          = "Gesamtmenge Geld im Postfach:";
UMM_INBOX_LABEL_TOTALDIAMONDS       = "Gesamtmenge Diamanten im Postfach:";

UMM_INBOX_STATUS_TAKEALLTAGGED      = "Automatisches Briefe öffnen - Bitte warten ...";
UMM_INBOX_STATUS_PREPARETAKEDELETE  = "Löschen der Briefe wird vorbereitet - Bitte warten ...";
UMM_INBOX_STATUS_RETURNTAGGED       = "Automatisches Briefe zurückschicken - Bitte warten ...";
UMM_INBOX_STATUS_DELETETAGGED       = "Automatisches Briefe löschen - Bitte warten ...";

-- Viewer
UMM_VIEWER_LABEL_FROM               = "Absender: ";
UMM_VIEWER_LABEL_SUBJECT            = "Betreff:";

UMM_VIEWER_BUTTON_REPLY             = "Antworten";
UMM_VIEWER_BUTTON_RETURN            = "Zurückschicken";
UMM_VIEWER_BUTTON_DELETE            = "Löschen";
UMM_VIEWER_BUTTON_CLOSE             = "Schließen";

UMM_VIEWER_ATTACHED                 = "Anhang:";
UMM_VIEWER_ATTACHMENTCOD            = "Nachnahmepreis:";
UMM_VIEWER_ATTACHMENTACCEPT         = "Nachnahme akzeptieren";
UMM_VIEWER_ATTACHMENT_NOT_ACCEPTED  = "Bitte Nachnahme akzeptieren auswählen und wiederholen.";

-- Composer
UMM_COMPOSER_ADDRESSEE              = "An:";
UMM_COMPOSER_SUBJECT                = "Betreff:";
UMM_COMPOSER_BUTTON_RESET           = "Zurücksetzen";
UMM_COMPOSER_BUTTON_SEND            = "Senden";
UMM_COMPOSER_ATTACHMENT             = "Anhang:";
UMM_COMPOSER_AUTOSUBJECT            = "Geld: ";
UMM_COMPOSER_SENDGOLD               = "Gold senden";
UMM_COMPOSER_SENDCOD                = "Nachnahme";

UMM_COMPOSER_CONFIRM_TEXT1          = "Sind sie sicher, das sie die angezeigte Anzahl Gold"; -- release 4.0.8.2506
UMM_COMPOSER_CONFIRM_TEXT2          = "an %s schicken wollen?";		-- release 4.0.8.2506
UMM_COMPOSER_CONFIRM_YES            = "Ja";							-- release 4.0.8.2506
UMM_COMPOSER_CONFIRM_NO             = "Nein";						-- release 4.0.8.2506

UMM_RECIPIENT_OWN                   = "Charaktere";
UMM_RECIPIENT_FRIEND                = "Freunde";
UMM_RECIPIENT_GUILD                 = "Gildenmitglieder";






-- Mass Send Items

UMM_MSI_MARKBUTTON1                 = "Rune";
UMM_MSI_MARKBUTTON2                 = "P. Rune";
UMM_MSI_MARKBUTTON3                 = "F. Stein";
UMM_MSI_MARKBUTTON4                 = "M. Stein";
UMM_MSI_MARKBUTTON5                 = "Allg. Mat.";
UMM_MSI_MARKBUTTON6                 = "R. Mat.";
UMM_MSI_MARKBUTTON7                 = "Essen";
UMM_MSI_MARKBUTTON8                 = "Trank";
UMM_MSI_MARKBUTTON9 				= "T6 Beutel";
UMM_MSI_MARKBUTTON10                = "T6 Clean";
UMM_MSI_MARKBUTTON11                = "Gefahr! T6";
UMM_MSI_MARKBUTTON12                = "T6 Rest";

UMM_MSI_MARKBUTTON13                = "Rez. Alche.";
UMM_MSI_MARKBUTTON14                = "Rez. Koch";
UMM_MSI_MARKBUTTON15                = "Rez. Schn.";
UMM_MSI_MARKBUTTON16                = "Rez. Schr.";
UMM_MSI_MARKBUTTON17                = "Rez. Rüstu.";
UMM_MSI_MARKBUTTON18                = "Rez. Waffe.";
UMM_MSI_MARKBUTTON19                = "Rez. Sonst.";
UMM_MSI_MARKBUTTON20                = "Erz";
UMM_MSI_MARKBUTTON21                = "Holz";
UMM_MSI_MARKBUTTON22                = "Kraut";
UMM_MSI_MARKBUTTON23                = "Karte";
UMM_MSI_MARKBUTTON24 				= "Gildemat.";

UMM_MSI_MARKBUTTON25                = "Dunkel Ei";
UMM_MSI_MARKBUTTON26                = "Erde Ei";
UMM_MSI_MARKBUTTON27                = "Feuer Ei";
UMM_MSI_MARKBUTTON28                = "Licht Ei";
UMM_MSI_MARKBUTTON29                = "Wasser Ei";
UMM_MSI_MARKBUTTON30                = "Rune Ei";
UMM_MSI_MARKBUTTON31 				= "Wind Ei";
UMM_MSI_MARKBUTTON32 				= "Dyn. Cene.";
UMM_MSI_MARKBUTTON33 				= "Mys. Cene.";
UMM_MSI_MARKBUTTON34 				= "Weh. Cene.";
UMM_MSI_MARKBUTTON35 				= "TQ-Mat.";
UMM_MSI_MARKBUTTON36 				= "Alle Button";

UMM_MSI_MARKBUTTON37                = "37";
UMM_MSI_MARKBUTTON38                = "38";
UMM_MSI_MARKBUTTON39                = "39";
UMM_MSI_MARKBUTTON40                = "40";
UMM_MSI_MARKBUTTON41 				= "41";
UMM_MSI_MARKBUTTON42 				= "42";
UMM_MSI_MARKBUTTON43 				= "43";
UMM_MSI_MARKBUTTON44 				= "44";
UMM_MSI_MARKBUTTON45 				= "45";
UMM_MSI_MARKBUTTON46 				= "46";
UMM_MSI_MARKBUTTON47 				= "47";
UMM_MSI_MARKBUTTON48 				= "48";



-- MassSendItems.xml → <Button name="$parentSlot29" inherits="UMMMassSendItemsSlotTemplate" id="29" />  einstellen 2x 29

UMM_MSI_MARK_LABEL                  = "Wähle:";
UMM_MSI_MARK_TOOLTIP1               = "Rune";
UMM_MSI_MARK_TOOLTIP2               = "Produktionsrune";
UMM_MSI_MARK_TOOLTIP3               = "Fusionsstein";
UMM_MSI_MARK_TOOLTIP4               = "Manastein";
UMM_MSI_MARK_TOOLTIP5               = "Allgemeines Material, Begleiter-Futter, Beziehung, Sphäre";
UMM_MSI_MARK_TOOLTIP6               = "Rohmaterial, Werkzeug, Verarbeitete Güter";
UMM_MSI_MARK_TOOLTIP7               = "Nahrung und Nachspeise";
UMM_MSI_MARK_TOOLTIP8               = "Trank";
UMM_MSI_MARK_TOOLTIP9				= "Nur T6-Beutel-Item";
UMM_MSI_MARK_TOOLTIP10              = "Nur cleane T6-Item";
UMM_MSI_MARK_TOOLTIP11              = "ACHTUNG!   T6-Item clean (Ini), mit Fähigkeit oder Gebunden (Questbelohnung → ABBRUCH beim Senden)";
UMM_MSI_MARK_TOOLTIP12              = "Nur T6-Item mit Fähigkeit";

UMM_MSI_MARK_TOOLTIP13              = "Rezept für Alchemist";
UMM_MSI_MARK_TOOLTIP14              = "Rezept für Koch";
UMM_MSI_MARK_TOOLTIP15              = "Rezept für Schneider";
UMM_MSI_MARK_TOOLTIP16              = "Rezept für Schreiner";
UMM_MSI_MARK_TOOLTIP17              = "Rezept für Rüstungsschmied";
UMM_MSI_MARK_TOOLTIP18				= "Rezept für Waffenschmied";
UMM_MSI_MARK_TOOLTIP19				= "Rezept Violett + für Möbel, Schmuck, Allgemein, Questgegenstände... (in Arbeit)";
UMM_MSI_MARK_TOOLTIP20				= "Erz";
UMM_MSI_MARK_TOOLTIP21				= "Holz";
UMM_MSI_MARK_TOOLTIP22				= "Kraut";
UMM_MSI_MARK_TOOLTIP23				= "Karte";
UMM_MSI_MARK_TOOLTIP24				= "Gildenbeitrag";
UMM_MSI_MARK_TOOLTIP25				= "Dunkel-Begleiter-Ei";
UMM_MSI_MARK_TOOLTIP26				= "Erde-Begleiter-Ei";
UMM_MSI_MARK_TOOLTIP27				= "Feuer-Begleiter-Ei";
UMM_MSI_MARK_TOOLTIP28				= "Licht-Begleiter-Ei";
UMM_MSI_MARK_TOOLTIP29				= "Wasser-Begleiter-Ei";
UMM_MSI_MARK_TOOLTIP30				= "Rune-Begleiter-Ei";
UMM_MSI_MARK_TOOLTIP31				= "Wind-Begleiter-Ei";
UMM_MSI_MARK_TOOLTIP32				= "Dynamisches Cenedril Material";
UMM_MSI_MARK_TOOLTIP33				= "Mystisches Cenedril Material";
UMM_MSI_MARK_TOOLTIP34				= "Wehrhaftes Cenedril Material";
UMM_MSI_MARK_TOOLTIP35				= "Material für Tagesquest";
UMM_MSI_MARK_TOOLTIP36				= "Alle Button werden benutzt";

UMM_MSI_MARK_TOOLTIP37				= "37";
UMM_MSI_MARK_TOOLTIP38				= "38";
UMM_MSI_MARK_TOOLTIP39				= "39";
UMM_MSI_MARK_TOOLTIP40				= "40";
UMM_MSI_MARK_TOOLTIP41				= "41";
UMM_MSI_MARK_TOOLTIP42				= "42";
UMM_MSI_MARK_TOOLTIP43				= "43";
UMM_MSI_MARK_TOOLTIP44				= "44";
UMM_MSI_MARK_TOOLTIP45				= "45";
UMM_MSI_MARK_TOOLTIP46				= "46";
UMM_MSI_MARK_TOOLTIP47				= "47";
UMM_MSI_MARK_TOOLTIP48				= "48";



UMM_MSI_MARK_TOOLTIPCLICK           = "Klicken um alle Gegenstände dieser Kategorie zu markieren.";

UMM_MSI_BUTTON_ADDRESSEE            = "An:";
UMM_MSI_BUTTON_RESET                = "Zurücksetzen";

UMM_MSI_MAILSTOSEND                 = "Briefe zu versenden: %d";
UMM_MSI_ADDRESSEE                   = "An:";
UMM_MSI_SUBJECT                     = "Betreff:";
UMM_MSI_COD                         = "Nachnahme";
UMM_MSI_STATUS                      = "Status:";
UMM_MSI_STATUS_SENDING              = "Versenden...";
UMM_MSI_STATUS_QUEUED               = "Warteschlange.";
UMM_MSI_BUTTON_SEND                 = "Senden";
UMM_MSI_BUTTON_COD                  = "Nachnahme";
UMM_MSI_BUTTON_CANCEL               = "Abbrechen";
UMM_MSI_SEND_STATUS                 = "Versenden %d von %d - Bitte warten...";
UMM_MSI_SEND_MAILBODY               = "Hallo %s\n\nIch benutze Ultimate Mail Mod um dir diesen Gegenstand zu schicken.\n\nViel Spass und guten Loot.\n\nFreundliche Grüße\n%s\n\n%s"; -- release 4.0.8.2506



-- Error messages

UMM_ERROR_CANTSENDSELF              = "Du kannst dir selbst keine Briefe schicken.";
UMM_ERROR_NOSUBJECT                 = "Bitte einen Betreff angeben.";
UMM_ERROR_CANTSENDBOUND             = "Du kannst keine Gebundenen Gegenstände versenden.";

UMM_ERROR_AUTOMATIONFAILED          = "Automatisierter Prozess fehlgeschlagen - Prozess gestoppt.";
UMM_ERROR_NOTHINGTAGGED             = "Bitte markiere einen oder mehrere Briefe!";
UMM_ERROR_CANTDELETE                = "Briefe mit Anhang konnten nicht gelöscht werden !";
UMM_ERROR_CANTRETURN                = "Zurückschicken des Briefes fehlgeschlagen !";
UMM_ERROR_CANTTAKECOD               = "Nachnahmebriefe konnten nicht automatisch angenommen werden !";
UMM_ERROR_CANTTAKE                  = "Markierter Brief trifft nicht die nötigen Entnahmebedingungen !";


-- #############################################################################
-- ##  Cherry's Kit: the modern mail window, its settings and /umm            ##
-- ##  Translated by pheenix; what the kit words differently follows theirs   ##
-- #############################################################################

-- The Mail Mod's own window parts, settings and messages (Library/Kit.lua)
UMM_ERROR_STILLSENDING              = "Die vorige Post wird noch verschickt – bitte warten.";
UMM_MSI_BOUNDSKIPPED                = " (%d gebunden, nicht verschickt)";
UMM_MSI_BUTTON_STOP                 = "Stopp";
UMM_MSI_BUTTON_SENDFAST             = "Schnell senden";
UMM_MSI_TIP_SEND                    = "Verschickt die markierten Gegenstände, je einen pro Brief. Ab 40 markierten kannst du zwischen schnell und sicher senden wählen.";
UMM_MSI_BUTTON_SENDSAFE             = "Sicher senden";
UMM_MSI_TIP_SENDFAST                = "Verschickt die Briefe so schnell, wie das Spiel sie annimmt – wie der ursprüngliche Senden-Knopf. Gut für wenige, aber ab etwa 60 Briefen bricht die Verbindung zum Server ab und du musst neu einloggen.";
UMM_MSI_TIP_SENDSAFE                = "Verschickt mit Abstand, macht alle 20 Briefe eine kurze Pause und versucht fehlgeschlagene noch einmal. So gehen weit über 60 Briefe am Stück, ohne neu einzuloggen. Etwas langsamer. Das Tempo stellst du unter /umm ein.";
UMM_MSI_STOPPING                    = "Halte nach diesem Brief an ...";
UMM_MSI_PAUSE                       = "%d von %d verschickt – kurze Pause, damit der Server mitkommt ...";
UMM_MSI_RETRY                       = "Brief %d von %d fehlgeschlagen (%s) – neuer Versuch in %d s ...";
UMM_MSI_DONE                        = "Massenversand fertig: %d von %d Briefen verschickt.";
UMM_MSI_STOPPED                     = "Massenversand angehalten: %d von %d Briefen verschickt. Was nicht verschickt wurde, bleibt markiert.";
UMM_MSI_GAVEUP                      = "%s: Dieser Brief ist %d-mal fehlgeschlagen (%s). Angehalten, damit nichts hängen bleibt.";
UMM_MSI_SKIPPED                     = "%s übersprungen: liegt nicht mehr in diesem Taschenplatz.";
UMM_COMPOSER_USELAST                = "Letzter";
UMM_COMPOSER_TIP_USELAST            = "Trägt bei \"An\" den letzten Empfänger ein, dem auf diesem Server erfolgreich Post geschickt wurde. Gilt für alle deine Charaktere dort.";
UMM_COMPOSER_TIP_GOLDPRESET         = "Trägt %s Gold bei \"Gold senden\" ein. Die Beträge änderst du unter /umm. Der Knopf füllt nur das Formular aus.";
UMM_SETTINGS_MAILSHORTCUTS          = "Post-Schnellknöpfe";
UMM_SETTINGS_TIP_MAILSHORTCUTS      = "Zeigt \"Letzter\" neben \"An\" und die Goldvorgaben: im modernen Fenster alle zehn, im klassischen die ersten zwei unter \"Gold senden\". Standardmäßig an. Die Einstellungen gelten für alle Charaktere, der Empfänger-Verlauf für die Charaktere des jeweiligen Servers.";
UMM_SETTINGS_GOLDPRESET             = "Goldvorgabe %d";
UMM_SETTINGS_SAVEPRESETS            = "Vorgaben speichern";
UMM_SETTINGS_PRESETHELP             = "Gilt für alle deine Charaktere. Das klassische Fenster zeigt die ersten zwei.";
UMM_SETTINGS_PRESETERROR            = "Bitte ganze Goldbeträge von 1 bis 999,999,999 eingeben.";
UMM_SETTINGS_PRESETSAVED            = "Goldvorgaben gespeichert.";
UMM_MENU_HISTORY                    = "Verlauf";
UMM_HISTORY_TITLE                   = "Empfänger-Verlauf";
UMM_RECIPIENT_HISTORY               = "Verlauf";
UMM_HISTORY_HELP                    = "Deine letzten 20 verschiedenen Empfänger auf diesem Server, neueste zuerst. Gilt für alle deine Charaktere dort. Klick auf einen Namen, um Post zu schreiben.";
UMM_HISTORY_EMPTY                   = "Noch keine Post erfolgreich verschickt.";
UMM_HISTORY_COUNT                   = "%d / 20 Empfänger";
UMM_MSI_RECENT_TITLE                = "Zuletzt verschickt";
UMM_MSI_RECENT_HELP                 = "Diesen Empfänger für den Massenversand nehmen. Ausgewählte Gegenstände bleiben ausgewählt; verschickt wird weiter mit Senden oder Nachnahme.";
UMM_MSI_SELECT_TITLE                = "Gegenstände auswählen";
UMM_MSI_SELECT_HELP                 = "Zieh einen Rahmen, um Gegenstände auszuwählen. Mit Strg/Umschalt kommen sie dazu, Esc bricht ab. Strg-Klick wählt alle gleichen Stapel.";
UMM_SETTINGS_CLASSICUI              = "Klassisches Postfenster";
UMM_SETTINGS_TIP_CLASSICUI          = "Aus (Standard): Am Briefkasten öffnet sich das moderne Postfenster. An: das klassische Ultimate-Mail-Mod-Fenster. Die Änderung gilt beim nächsten Öffnen eines Briefkastens, ohne UI neu zu laden. Auch /umm ui modern|classic.";
UMM_UI_NOW                          = "Postfenster: %s. Gilt beim nächsten Öffnen eines Briefkastens.";
UMM_UI_MODERN                       = "modern";
UMM_UI_CLASSIC                      = "klassisch";
UMM_SETTINGS_SCALE                  = "Größe des Postfensters";
UMM_SETTINGS_TIP_SCALE              = "Größe des modernen Postfensters. 1 ist die Standardgröße, möglich sind 0.7 bis 1.5. Das Fenster ändert sich sofort. Auch /umm scale <0.7 - 1.5>.";
UMM_SETTINGS_AUTOLIST               = "Namensliste von selbst öffnen";
UMM_SETTINGS_TIP_AUTOLIST           = "An (Standard): Die Namensliste öffnet sich, wenn du im modernen Postfenster in ein \"An\"-Feld klickst oder darin tippst. Aus: nur über den Knopf neben \"An\". Auch /umm namelist on|off.";
UMM_SETTINGS_USEINBOX               = "Gold aus der Post verwenden";
UMM_SETTINGS_TIP_USEINBOX           = "An (Standard): Hat dieser Charakter nicht genug Gold, nimmt Senden es aus den Goldbriefen im Posteingang, einen Brief nach dem anderen. Die Liste der Schritte zeigt das, bevor etwas rausgeht. Aus: Es wird nur das Gold dieses Charakters verschickt. Auch /umm inboxgold on|off.";
UMM_SETTINGS_ASKRETURN              = "Vor dem Zurücksenden nachfragen";
UMM_SETTINGS_TIP_ASKRETURN          = "An (Standard): Beide Postfenster fragen nach, bevor sie Post an den Absender zurückschicken, denn das lässt sich nicht rückgängig machen. Auch /umm askreturn on|off.";
UMM_RETURN_CONFIRM_ONE              = "Diesen Brief zurücksenden?";
UMM_RETURN_CONFIRM_MANY             = "%d Briefe zurücksenden?";
UMM_INBOX_SKIPPED_BAGFULL           = "%d Briefe mit Gegenständen bleiben im Posteingang: In den Taschen ist kein Platz (das Spiel gibt dann weder Gegenstände noch Gold heraus).";
UMM_INBOX_SKIPPED_BAGFULL1          = "%d Brief mit Gegenständen bleibt im Posteingang: In den Taschen ist kein Platz (das Spiel gibt dann weder Gegenstände noch Gold heraus).";
UMM_REASON_STOPPED                  = "angehalten";
UMM_REASON_ATTACH                   = "Gegenstand ließ sich nicht anhängen";
UMM_REASON_TIMEOUT                  = "keine Antwort vom Spiel";
UMM_REASON_SERVER                   = "vom Server abgelehnt";
UMM_REASON_MAILBOX                  = "Briefkasten geschlossen";
UMM_REASON_GOLD                     = "nicht genug Gold";
UMM_REASON_MISSING                  = "der Brief ist nicht mehr da";
UMM_REASON_CAP                      = "Goldgrenze";
UMM_REASON_TAKE                     = "es kam nichts an";

-- /umm (UltimateMailMod.lua)
UMM_SLASH_OFF                       = "Ultimate Mail Mod ist in Cherry's Kit ausgeschaltet (/ck).";
UMM_SLASH_HELP_WINDOW               = "/umm : Einstellungen   /umm help : diese Liste";
UMM_SLASH_HELP_FASTDELAY            = "/umm fastdelay <Sekunden> : Schnell senden, Wartezeit zwischen zwei Briefen (0.1 - 10)";
UMM_SLASH_HELP_DELAY                = "/umm delay <Sekunden> : Sicher senden, Wartezeit zwischen zwei Briefen (0.2 - 10)";
UMM_SLASH_HELP_BATCH                = "/umm batch <Briefe> <Sekunden> : Pause nach so vielen Briefen (0 = nie)";
UMM_SLASH_HELP_RETRIES              = "/umm retries <n> : so oft neu versuchen, bevor angehalten wird (0 - 10)";
UMM_SLASH_HELP_STOP                 = "/umm stop : hält den Massenversand nach dem aktuellen Brief an";
UMM_SLASH_HELP_TRACE                = "/umm trace [on|off|clear|all] : die letzten Post-Ereignisse, zur Fehlersuche";
UMM_SLASH_HELP_CHECK                = "/umm x : Prüfung – Versandplatz, Cursor und Sendezustand";
UMM_SLASH_HELP_SLOTCHECK            = "/umm slotcheck on|off : warten, bis der Gegenstand im Versandplatz liegt (Standard: an)";
UMM_SLASH_HELP_SHORTCUTS            = "/umm shortcuts on|off : Knöpfe \"Letzter\" und Goldvorgaben (Standard: an)";
UMM_SLASH_HELP_GOLD                 = "/umm gold <Betrag1> <Betrag2> ... : Goldvorgaben setzen, bis zu zehn (- für keinen Knopf)";
UMM_SLASH_HELP_INBOXGOLD            = "/umm inboxgold on|off : Senden darf Gold aus dem Posteingang nehmen (Standard: an)";
UMM_SLASH_HELP_ASKRETURN            = "/umm askreturn on|off : nachfragen, bevor Post zum Absender zurückgeht (Standard: an)";
UMM_SLASH_HELP_UI                   = "/umm ui modern|classic : welches Postfenster ein Briefkasten öffnet (Standard: modern)";
UMM_SLASH_HELP_SCALE                = "/umm scale <0.7 - 1.5> : Größe des modernen Postfensters (Standard: 1)";
UMM_SLASH_HELP_NAMELIST             = "/umm namelist on|off : die Namensliste öffnet sich bei \"An\" von selbst (Standard: an)";
UMM_SLASH_PACING                    = "Schnell senden: %.1f s zwischen Briefen. Sicher senden: %.1f s zwischen Briefen, %.0f s Pause alle %d Briefe, %d neue Versuche";
UMM_SLASH_NOTSENDING                = "es wird gerade nichts verschickt";
UMM_SLASH_ON                        = "an";
UMM_SLASH_OFFWORD                   = "aus";
UMM_SLASH_NOW                       = "%s: %s (/umm %s on|off)";
UMM_SLASH_GOLDNOW                   = "Goldvorgaben: %s";
UMM_SLASH_SCALENOW                  = "Größe des Postfensters: %.2f (/umm scale 0.7 - 1.5)";
UMM_SLASH_TRACEON                   = "Protokoll: Post-Ereignisse erscheinen jetzt sofort im Chat";
UMM_SLASH_TRACEOFF                  = "Protokoll: nicht mehr im Chat (wird weiter aufgezeichnet)";
UMM_SLASH_TRACECLEAR                = "Protokoll geleert";

-- Settings window (Menu/Settings.lua)
UMM_SET_TITLE                       = "Ultimate Mail Mod  ·  Einstellungen";
UMM_SET_HEAD_SPEED                  = "Versandtempo";
UMM_SET_HEAD_GOLD                   = "Goldvorgaben";
UMM_SET_HEAD_WINDOW                 = "Postfenster";
UMM_SET_HEAD_OPTIONS                = "Optionen";
UMM_SET_HEAD_TOOLS                  = "Werkzeuge";
UMM_SET_FAST                        = "Schnell senden: Wartezeit";
UMM_SET_SAFE                        = "Sicher senden: Wartezeit";
UMM_SET_BATCH                       = "Sicher senden: Pause nach";
UMM_SET_PAUSE                       = "Sicher senden: Pausenlänge";
UMM_SET_RETRIES                     = "Sicher senden: neue Versuche";
UMM_SET_SECONDS                     = "%s s";
UMM_SET_MAILS                       = "%s Briefe";
UMM_SET_NEVER                       = "nie";
UMM_SET_TIMES                       = "%s-mal";
UMM_SET_DEFAULT_WAS                 = "Standard: %s. Jetzt: %s.";
UMM_SET_TIP_FAST                    = "Sekunden zwischen zwei Briefen bei \"Schnell senden\". Weniger ist schneller, aber ab etwa 60 schnellen Briefen kann der Server die Verbindung trennen. Auch /umm fastdelay.";
UMM_SET_TIP_SAFE                    = "Sekunden zwischen zwei Briefen bei \"Sicher senden\". Mehr ist schonender für die Verbindung. Auch /umm delay.";
UMM_SET_TIP_BATCH                   = "\"Sicher senden\" macht nach so vielen Briefen eine Pause. 0 = keine Pausen. Auch /umm batch.";
UMM_SET_TIP_PAUSE                   = "Wie lange die Pause bei \"Sicher senden\" dauert, in Sekunden. Auch /umm batch.";
UMM_SET_TIP_RETRIES                 = "Wie oft \"Sicher senden\" einen Brief neu versucht, wenn das Spiel ihn ablehnt, bevor es aufgibt und anhält. Auch /umm retries.";
UMM_SET_SPEEDDEFAULTS               = "Standardtempo";
UMM_SET_TIP_SPEEDDEFAULTS           = "Setzt die fünf Tempo-Werte auf Standard zurück. Sonst ändert sich nichts.";
UMM_SET_SPEEDS_RESET                = "Versandtempo auf Standard zurückgesetzt";
UMM_SET_SLOTCHECK                   = "Auf Gegenstand im Versandplatz warten";
UMM_SET_TIP_SLOTCHECK               = "An (Standard): Ein Brief geht erst raus, wenn das Spiel seinen Gegenstand im Versandplatz zeigt. So geht kein Brief leer oder mit falschem Gegenstand raus. Auch /umm slotcheck on|off.";
UMM_SET_SOUND                       = "Ton bei neuer Post";
UMM_SET_TIP_SOUND                   = "Spielt einen Ton, wenn neue Post kommt. Standardmäßig an. Auch /umm sound.";
UMM_SET_EVENTS                      = "Post-Ereignisse im Chat";
UMM_SET_TIP_EVENTS                  = "Schreibt jeden Schritt beim Versenden sofort in den Chat (zur Fehlersuche). Nach UI neu laden wieder aus. Auch /umm trace on|off.";
UMM_SET_PRESET_HINT                 = "kein Knopf";
UMM_SET_TIP_PRESET                  = "Ein Goldknopf im Reiter \"Senden\": Ein Klick dort zählt diesen Betrag dazu, ein Rechtsklick zieht ihn wieder ab. Ist das Feld leer, gibt es den Knopf nicht.";
UMM_SET_PRESETS_DIRTY               = "Noch nicht gespeichert: Drück Enter oder klick auf \"Vorgaben speichern\".";
UMM_SET_TIP_SAVEPRESETS             = "Speichert alle zehn Goldvorgaben. Enter in einem Feld speichert ebenfalls.";
UMM_SET_CHECK                       = "Prüfung starten";
UMM_SET_TIP_CHECK                   = "Schreibt in den Chat, was UMM gerade sieht (Briefkasten, Versandplatz, Cursor, Tempo). Auch /umm x.";
UMM_SET_TRACE                       = "Protokoll zeigen";
UMM_SET_TIP_TRACE                   = "Schreibt die letzten 30 Post-Ereignisse in den Chat, zum Weitergeben, wenn etwas schiefging. Auch /umm trace.";
UMM_SET_DEFAULTS                    = "Alles zurücksetzen";
UMM_SET_TIP_DEFAULTS                = "Setzt jede Einstellung in diesem Fenster auf Standard zurück (fragt vorher nach): Tempo, Fenstergröße, Kästchen und Goldvorgaben.";
UMM_SET_ASK_DEFAULTS                = "Alle Einstellungen in diesem Fenster auf Standard zurücksetzen?";
UMM_SET_DEFAULTS_DONE               = "alle Einstellungen stehen wieder auf Standard";
UMM_SET_RESET                       = "Eigene Charaktere vergessen";
UMM_SET_TIP_RESET                   = "Vergisst die Liste deiner Charaktere auf diesem Server (fragt vorher nach). Sie füllt sich wieder, wenn du dich einloggst, und aus der Liste im Login-Bildschirm.";
UMM_SET_ASK_RESET                   = "Die Liste deiner Charaktere auf diesem Server vergessen?";
UMM_SET_YES                         = "Ja";
UMM_SET_NO                          = "Nein";
UMM_SET_FAILED                      = "Das Einstellungsfenster konnte nicht geladen werden (%s). /umm help zeigt jede Einstellung als Befehl.";

-- Modern window: frame and tabs (Modern/Core.lua, Modern/Skin.lua)
UMM_M_TAB_INBOX                     = "Posteingang";
UMM_M_TAB_COMPOSE                   = "Senden";
UMM_M_TAB_GOLD                      = "Goldversand";
UMM_M_TAB_MASS                      = "Massenversand";
UMM_M_TAB_ACTIVITY                  = "Aktivität";
UMM_M_ONHAND                        = "Gold dieses Charakters";
UMM_M_SETTINGS                      = "Einstellungen (/umm)";
UMM_M_SETTINGS_TIP                  = "Tempo, Töne, Goldvorgaben und der Wechsel zurück zum klassischen Postfenster.";
UMM_M_CLOSE                         = "Briefkasten schließen";
UMM_M_STOP                          = "Stopp";
UMM_M_STOP_TIP                      = "Hält nach dem Brief an, der gerade unterwegs ist. Was nicht verschickt wurde, bleibt, wie es ist.";
UMM_M_READY                         = "Bereit.";
UMM_M_INBOX_TIP                     = "Klicken, um den Posteingang neu zu laden: Post, die bei offenem Briefkasten kam, wird dann angezeigt.";
UMM_M_INBOX_WALK                    = "Bei offenem Briefkasten kam neue Post. Schließ den Briefkasten und klick ihn erneut an, um sie zu sehen.";
UMM_M_INBOX_NEWMAIL                 = "Neue Post ist da. Klick auf \"Posteingang\", um sie zu laden.";
UMM_M_INBOX_BUSY                    = "Neue Post lädt, sobald der Brief unterwegs fertig ist: Klick dann auf \"Posteingang\".";
UMM_M_DRAG_TIP                      = "Ziehen, um das Fenster zu verschieben.";
UMM_M_NO                            = "Nein";
UMM_MODERN_FAILED                   = "Das moderne Postfenster konnte nicht geladen werden (%s). Stattdessen öffnet sich das klassische; /umm ui classic behält es bei.";
UMM_M_PASTE_NONE                    = "Strg+V hat nichts eingefügt: Die Zwischenablage enthält keinen Text, oder er beginnt mit einem Zeilenumbruch.";

-- Names (Modern/Picker.lua)
UMM_M_PICK_ALL                      = "Alle";
UMM_M_PICK_RECENT                   = "Zuletzt";
UMM_M_PICK_MINE                     = "Meine";
UMM_M_PICK_FRIENDS                  = "Freunde";
UMM_M_PICK_GUILD                    = "Gilde";
UMM_M_PICK_NONE                     = "Kein Name passt. Gib den ganzen Namen ein.";
UMM_M_CO_TO                         = "An";
UMM_M_CO_TO_HINT                    = "Name";
UMM_M_CO_PICK_TIP                   = "Namen: zuletzt angeschrieben, deine Charaktere, Freunde, Gilde.";
UMM_M_CO_LAST                       = "Letzter";
UMM_M_CO_LAST_TIP                   = "Trägt bei \"An\" den Namen ein, dem du auf diesem Server zuletzt geschrieben hast. Gilt für alle deine Charaktere dort.";
UMM_M_CO_YOU                        = "das bist du";
UMM_M_CO_WHO_OWN                    = "dein Charakter";
UMM_M_CO_WHO_FRIEND                 = "Freund";
UMM_M_CO_WHO_GUILD                  = "Gilde";

-- The steps and the check before sending (Modern/Review.lua, Plan.lua, Queue.lua)
UMM_M_GO_TITLE                      = "Gold";
UMM_M_GO_HAND                       = "Auf diesem Charakter";
UMM_M_GO_INBOX                      = "Im Posteingang";
UMM_M_GO_INBOXN                     = "%s in %d Briefen";
UMM_M_GO_INBOXN1                    = "%s in %d Brief";
UMM_M_GO_NONE                       = "keine Goldbriefe";
UMM_M_RV_STEPS                      = "Das passiert beim Senden";
UMM_M_RV_TITLE                      = "Vor dem Senden prüfen";
UMM_M_RV_SUMMARY                    = "Briefe: %d, in dieser Reihenfolge. \"Stopp\" (unten rechts) hält nach dem Brief an, der gerade unterwegs ist.";
UMM_M_RV_SUMMARY_TAKES              = "Briefe: %d. Gold-Entnahmen aus dem Posteingang: %d. Alles in dieser Reihenfolge; \"Stopp\" (unten rechts) hält nach dem Brief an, der gerade unterwegs ist.";
UMM_M_RV_BACK                       = "Zurück";
UMM_M_RV_TAKE                       = "Aus dem Brief von %s";
UMM_M_RV_GOLD                       = "Gold";
UMM_M_RV_TO                         = "%s an %s";
UMM_M_RV_TEXT                       = "Text";
UMM_M_RV_TEXTPART                   = "Text %d/%d";
UMM_M_RV_NOTE                       = " + der Text";
UMM_M_RV_PART                       = " + Text %d/%d";
UMM_M_RV_COD                        = "Nachnahme %s";
UMM_M_CO_SEND                       = "Senden";
UMM_M_CO_SENDN                      = "%d Briefe senden";
UMM_M_ERR_TO                        = "Bitte bei \"An\" einen Namen eingeben.";
UMM_M_ERR_SELF                      = "Du kannst dir nicht selbst Post schicken (%s).";
UMM_M_ERR_SUBJECT                   = "Bitte einen Betreff eingeben.";
UMM_M_ERR_NOTHING                   = "Noch nichts zu senden: Schreib einen Brief, füge einen Gegenstand hinzu oder gib Gold ein.";
UMM_M_ERR_SHORT                     = "Es fehlen %s Gold, das im Posteingang schon mitgezählt.";
UMM_M_ERR_SHORT_HAND                = "Im Beutel fehlen %s Gold.";
UMM_M_ERR_SHORT_TICK                = "Haken rechts: Senden nimmt auch Gold aus dem Posteingang.";
UMM_M_Q_SENDING                     = "Sende %d von %d an %s ...";
UMM_M_Q_TAKING                      = "Entnehme %s Gold aus dem Brief von %s ...";
UMM_M_Q_DONE                        = "Fertig: %d von %d Briefen verschickt.";
UMM_M_Q_DONE1                       = "Fertig: Der Brief ist verschickt.";
UMM_M_Q_STOPPED                     = "Angehalten: %d von %d Briefen verschickt. Was nicht verschickt wurde, ist noch da.";
UMM_M_Q_STOPPED1                    = "Angehalten: Der Brief wurde nicht verschickt.";
UMM_M_Q_NOGOLD                      = "Angehalten: Dieser Charakter hat das Gold für den nächsten Brief nicht mehr.";
UMM_M_Q_TAKEFAILED                  = "Angehalten: %s Gold aus dem Brief von %s ist nicht angekommen (Goldgrenze, oder der Brief hat sich geändert).";
UMM_M_Q_NOTFOUND                    = "Angehalten: Der Brief von %s mit %s Gold ist nicht mehr im Posteingang.";
UMM_M_Q_CAP                         = "Angehalten: Mit %s Gold käme der Charakter über die 999,999,999, die er tragen kann.";
UMM_M_Q_SKIPPED                     = "%s übersprungen: %s.";
UMM_M_REASON_MOVED                  = "liegt nicht mehr in diesem Taschenplatz";
UMM_M_REASON_SELF                   = "das ist dieser Charakter";
UMM_M_REASON_SUBJECT                = "kein Betreff";
UMM_M_REASON_BOUND                  = "der Gegenstand ist gebunden";

-- Compose (Modern/Compose.lua)
UMM_M_CO_SUBJECT                    = "Betreff";
UMM_M_CO_SUBJECT_HINT               = "Leer: Briefe mit Gegenstand nehmen dessen Namen";
UMM_M_CO_BODY_HINT                  = "Text. Länger als ein Brief fasst? Er geht dann in nummerierten Teilen raus.";
UMM_M_CO_COUNT                      = "%s / 2,000";
UMM_M_CO_COUNT_PARTS                = "%s Zeichen: %d Briefe, im Betreff nummeriert";
UMM_M_CO_ITEMS                      = "Gegenstände";
UMM_M_CO_SLOT_TIP                   = "Klicken, um ihn aus diesem Brief zu nehmen.";
UMM_M_CO_ADD                        = "Gegenstand hinzufügen";
UMM_M_CO_ADD_TIP                    = "Leg einen Gegenstand aus deinen Taschen hier ab (oder klick hier, während du einen hältst). Er geht in einem eigenen Brief an denselben Namen, mit demselben Betreff.";
UMM_M_CO_BOUND                      = "%s ist gebunden und kann nicht verschickt werden.";
UMM_M_CO_TWICE                      = "%s ist schon in diesem Brief.";
UMM_M_CO_FULL                       = "Hier höchstens 10 Gegenstände. Für mehr den Massenversand nutzen.";
UMM_M_CO_GONE                       = "%s liegt nicht mehr in diesem Taschenplatz und wurde aus dem Brief genommen.";
UMM_M_CO_BAGERR                     = "Das Spiel hat nicht gemeldet, aus welchem Taschenplatz der Gegenstand kam. Verschieb ein paar Gegenstände in der Tasche und versuch es erneut.";
UMM_M_CO_COD                        = "Nachnahme";
UMM_M_CO_COD_TIP                    = "Angehakt: Das Feld daneben ist der Nachnahme-Preis – das Gold, das jeder Brief mit Gegenstand verlangt, bevor der Empfänger den Gegenstand nehmen kann. Nicht angehakt (immer zu Beginn): Das Feld ist Gold für den Namen bei \"An\". Umschalten leert das Feld.";
UMM_M_CO_COD_HINT                   = "Preis je Gegenstand";
UMM_M_CO_GOLD                       = "Gold";
UMM_M_CO_GOLD_HINT                  = "Gold senden";
UMM_M_CO_GOLD_TIP                   = "Gold für den Namen bei \"An\". Ein Brief fasst bis zu 999,999,999; mehr geht auf mehrere Briefe verteilt raus. Mit Text und ohne Gegenstände geht es im selben Brief. Gold für mehrere Namen: Reiter \"Goldversand\".";
UMM_M_CO_GOLD_CLEAR                 = "Goldfeld leeren";
UMM_M_CO_PRESET_TIP                 = "Klick: zählt im Goldfeld %s dazu. Rechtsklick: zieht es wieder ab.";
UMM_M_CO_PRESET_COD                 = "Klick: zählt beim Nachnahme-Preis %s dazu. Rechtsklick: zieht es wieder ab.";
UMM_M_CO_PRESET_LESS                = "Im Feld steht weniger als %s.";
UMM_M_CO_PRESET_MORE                = "Mehr als %s passt nicht in das Feld.";
UMM_M_CO_SUM                        = "Zusammen: %s";
UMM_M_CO_ADDSUM                     = "Eigener Brief";
UMM_M_CO_ADDSUM_TIP                 = "Behält den Betrag im Feld als eigene Summe: jede Summe geht in einem eigenen Brief an den Namen bei \"An\", danach das Gold im Feld. Das Feld wird für den nächsten Betrag geleert.";
UMM_M_CO_SUM_TAB_TIP                = "%s Gold in einem eigenen Brief. Klick: nimmt diese Summe wieder heraus.";
UMM_M_CO_SUM_FULL                   = "Kein Platz für weitere Summen: erst diese senden oder eine herausnehmen.";
UMM_M_CO_SUM_NONE                   = "Erst einen Betrag eingeben, dann behält + ihn als eigenen Brief.";
UMM_M_PS_OPEN                       = "Goldvorgaben";
UMM_M_PS_OPEN_TIP                   = "Die Beträge dieser Knöpfe stellst du in den Einstellungen ein: bis zu zehn, ein leeres Feld hat keinen Knopf.";
UMM_M_CO_COD_ITEM                   = "Nachnahme braucht einen Gegenstand.";
UMM_M_CO_COD_AMOUNT                 = "Bitte den Nachnahme-Preis eingeben.";
UMM_M_CO_RESET                      = "Leeren";
UMM_M_CO_RESET_TIP                  = "Leert Betreff, Text, Gegenstände und Gold; \"An\" bleibt. Nochmal klicken leert auch \"An\".";
UMM_M_CO_EMPTY                      = "Schreib einen Brief, leg Gegenstände auf + oder gib Gold ein.";
UMM_M_CO_STEPS_HELP                 = "Hier steht jeder Brief, den Senden verschickt, der Reihe nach: Gegenstände einzeln, langer Text in Teilen, Gold aus dem Posteingang, wo das dieses Charakters nicht reicht.";
UMM_M_CO_PLAN_MAIN                  = "%d Briefe an %s";
UMM_M_CO_PLAN_MAIN1                 = "%d Brief an %s";
UMM_M_CO_PLAN_ITEMS                 = "%d mit Gegenstand";
UMM_M_CO_PLAN_PARTS                 = "Text in %d Teilen";
UMM_M_CO_PLAN_GOLDPART              = "%s Gold";
UMM_M_CO_PLAN_TAKES                 = "Nimmt das Gold aus %d Briefen im Posteingang, einen nach dem anderen.";
UMM_M_CO_PLAN_TAKES1                = "Nimmt das Gold aus %d Brief im Posteingang.";
UMM_M_CO_PLAN_COD                   = "Nachnahme %s bei jedem Brief mit Gegenstand.";

-- Gold mail (Modern/Gold.lua)
UMM_M_GV_NAME                       = "Name";
UMM_M_GV_AMOUNT                     = "Gold";
UMM_M_GV_ALL_HINT                   = "Betrag für alle";
UMM_M_GV_ASSIGN                     = "Allen zuweisen";
UMM_M_GV_ASSIGN_TIP                 = "Trägt den Betrag links in jede Zeile ein, in der ein Name steht. Einzelne Zeilen kannst du danach noch ändern.";
UMM_M_GV_ASSIGN_NONE                = "Trag zuerst mindestens einen Namen ein.";
UMM_M_GV_ASSIGN_AMOUNT              = "Gib zuerst den Betrag für alle ein.";
UMM_M_GV_FILL                       = "Post-Gold weiterschicken";
UMM_M_GV_FILL_TIP                   = "Eine Zeile je Goldbrief im Posteingang (bis zu 30), der größte zuerst, jede mit dem Gold dieses Briefs. Namen, die schon in den Zeilen stehen, bleiben. Senden nimmt das Gold aus diesen Briefen und schickt es weiter, einen Brief nach dem anderen, damit dieser Charakter nie mehr als 999,999,999 trägt.";
UMM_M_GV_FILL_MORE                  = "Noch %d Goldbriefe im Posteingang: höchstens 30 Zeilen, für den Rest noch einmal senden.";
UMM_M_GV_FILL_MORE1                 = "Noch %d Goldbrief im Posteingang: höchstens 30 Zeilen, für den Rest noch einmal senden.";
UMM_M_GV_CLEAR                      = "Leeren";
UMM_M_GV_CLEAR_TIP                  = "Leert die Beträge; die Namen bleiben. Nochmal klicken leert auch die Namen.";
UMM_M_GV_LINE_TIP                   = "Diese Zeile leeren";
UMM_M_GV_EMPTY                      = "Eine Zeile je Goldbrief: ein Name und ein Betrag.";
UMM_M_GV_HELP                       = "Hier steht jeder Goldbrief in der Reihenfolge, in der er rausgeht, mit dem Gold aus dem Posteingang, wo das dieses Charakters nicht reicht.";
UMM_M_GV_NONAME                     = "Zeile %d hat Gold, aber keinen Namen.";
UMM_M_GV_NOGOLD                     = "%d Namen ohne Gold werden ausgelassen.";
UMM_M_GV_NOGOLD1                    = "%d Name ohne Gold wird ausgelassen.";
UMM_M_GV_PLAN                       = "%d Goldbriefe, %s Gold";
UMM_M_GV_PLAN1                      = "%d Goldbrief, %s Gold";

-- Mass send (Modern/Mass.lua)
UMM_M_MS_SEARCH                     = "Nach Namen markieren (Enter)";
UMM_M_MS_SEARCH_TIP                 = "Gegenstände, deren Name diese Buchstaben enthält, bleiben hell; Enter markiert sie alle. In den Taschen: Ein Klick markiert einen Gegenstand oder wählt ihn ab, Strg-Klick jeden Stapel davon. Ein Rahmen markiert, was darin liegt; beginnt er auf einem markierten Gegenstand, wählt er ab.";
UMM_M_MS_MARKED                     = "Markiert";
UMM_M_MS_UNMARK_TIP                 = "Klicken, um alle davon abzuwählen.";
UMM_M_MS_CAT_TIP                    = "Klicken, um jeden Gegenstand dieser Art in deinen Taschen zu markieren.";
UMM_M_MS_CAT_TO                     = "Trägt bei leerem \"An\" %s ein (Recipient/Characters.lua).";
UMM_M_MS_ALLCATS                    = "Alle Kategorien";
UMM_M_MS_ALLCATS_TIP                = "Klicken, um jeden Gegenstand aller Arten hier zu markieren.";
UMM_M_MS_ALL                        = "Alle";
UMM_M_MS_NONE                       = "Nichts markiert. Klick Gegenstände an, zieh einen Rahmen oder klick eine Kategorie unter den Taschen.";
UMM_M_MS_SUMMARY                    = "%d markiert: %d Briefe an %s";
UMM_M_MS_SUMMARY1                   = "%d markiert: %d Brief an %s";
UMM_M_MS_SUMMARY_NOTO               = "%d markiert: Gib bei \"An\" einen Namen ein.";
UMM_M_MS_BOUND                      = "  (%d gebunden, ausgelassen)";
UMM_M_MS_CLEAR                      = "Alle abwählen";
UMM_M_MS_COD                        = "Nachnahme";
UMM_M_MS_COD_TIP                    = "Angehakt: Eine Liste fragt für jede Art markierter Gegenstände nach einem Preis. Jeder ihrer Briefe verlangt dann so viel Gold, bevor der Empfänger den Gegenstand nehmen kann. Ein Gegenstand ohne Preis geht ohne Nachnahme raus; Senden fragt vorher nach.";
UMM_M_MS_COD_TITLE                  = "Nachnahme-Preise";
UMM_M_MS_COD_ALL_HINT               = "Preis für alle";
UMM_M_MS_COD_ASSIGN                 = "Allen zuweisen";
UMM_M_MS_COD_ASSIGN_TIP             = "Setzt den Preis links bei allen markierten Gegenständen. Ein leeres Feld nimmt die Preise weg.";
UMM_M_MS_COD_BACK                   = "Taschen";
UMM_M_MS_COD_BACK_TIP               = "Zeigt wieder die Taschen, um weitere Gegenstände zu markieren. Die Preise bleiben.";
UMM_M_MS_COD_PRICES                 = "Preise";
UMM_M_MS_COD_PRICES_TIP             = "Zeigt die Liste mit einem Nachnahme-Preis je markiertem Gegenstand.";
UMM_M_MS_COD_EMPTY                  = "Noch nichts markiert: Geh zu den Taschen und markiere Gegenstände.";
UMM_M_MS_COD_ITEM                   = "Gegenstand";
UMM_M_MS_COD_MAILS                  = "Briefe";
UMM_M_MS_COD_PRICE                  = "Preis je Brief";
UMM_M_MS_COD_ROW_HINT               = "ohne Nachnahme";
UMM_M_MS_COD_SUM                    = "Nachnahme bei %d davon, zusammen %s Gold.";
UMM_M_MS_COD_NEED                   = "Nachnahme ist angehakt: Gib mindestens einen Preis ein.";
UMM_M_MS_COD_FREE                   = "Ohne Preis: %d";
UMM_M_MS_COD_FREE_TEXT              = "Diese gehen ohne Nachnahme raus, der Empfänger bekommt sie also umsonst: %s";
UMM_M_MS_COD_FREE_YES               = "Trotzdem senden";
UMM_M_MS_SAFE                       = "Sicher senden %d";
UMM_M_MS_FAST                       = "Schnell senden";
UMM_M_MS_TOSET                      = "Diese Kategorie geht an %s (Recipient/Characters.lua).";
UMM_M_MS_TAG9                       = "Btl";
UMM_M_MS_TAG12                      = "Fäh";
UMM_M_MS_TAG14                      = "Ko";
UMM_M_MS_TAG15                      = "Sn";
UMM_M_MS_TAG16                      = "Sr";
UMM_M_MS_TAG17                      = "Rü";
UMM_M_MS_TAG18                      = "Wf";
UMM_M_MS_TAG25                      = "Du";
UMM_M_MS_TAG26                      = "Er";
UMM_M_MS_TAG27                      = "Fe";
UMM_M_MS_TAG34                      = "Weh";

-- Inbox (Modern/Inbox.lua)
UMM_M_IN_ALL                        = "Alle";
UMM_M_IN_GOLD                       = "Gold";
UMM_M_IN_ITEMS                      = "Gegenstände";
UMM_M_IN_UNREAD                     = "Ungelesen";
UMM_M_IN_CHIP_TIP                   = "Zeigt nur diese Briefe. Die Zahl gibt an, wie viele.";
UMM_M_IN_FROM                       = "Von: %s";
UMM_M_IN_FROM_ANY                   = "allen";
UMM_M_IN_FROM_OWN                   = "mir";
UMM_M_IN_FROM_FRIEND                = "Freunden";
UMM_M_IN_FROM_GUILD                 = "Gilde";
UMM_M_IN_FROM_OTHER                 = "anderen";
UMM_M_IN_FROM_TIP                   = "Klicken zum Umschalten: Post von allen, deinen Charakteren, Freunden, deiner Gilde, allen anderen.";
UMM_M_IN_SEARCH                     = "Absender oder Betreff suchen";
UMM_M_IN_CHECKALL                   = "Alle anhaken";
UMM_M_IN_UNCHECK                    = "%d abwählen";
UMM_M_IN_CHECK_TIP                  = "Hakt jeden Brief an, den die Liste zeigt. Strg-Klick auf einen Brief (oder sein Kästchen) hakt ihn an, Umschalt-Klick alles bis dorthin.";
UMM_M_IN_TAKEALL                    = "Alle %d nehmen";
UMM_M_IN_TAKE                       = "%d nehmen";
UMM_M_IN_TAKE_TIP                   = "Nimmt Gold und Gegenstände aus den angehakten Briefen, oder aus jedem Brief der Liste, wenn keiner angehakt ist. Nachnahme-Briefe bleiben außen vor, ebenso Gold, mit dem dieser Charakter über 999,999,999 käme.";
UMM_M_IN_RETURN                     = "%d zurücksenden";
UMM_M_IN_RETURN_TIP                 = "Schickt die angehakten Briefe mit allem, was noch dranhängt, an ihre Absender zurück.";
UMM_M_IN_RETURN_ASK                 = "Alles, was dranhängt, geht zurück an: %s";
UMM_M_IN_DELETE                     = "%d löschen";
UMM_M_IN_DELETE_TIP                 = "Löscht die angehakten Briefe, die leer sind. Ist keiner angehakt: jeden Brief der Liste, der leer und schon gelesen ist.";
UMM_M_IN_CLEAN                      = "Geleerte löschen";
UMM_M_IN_CLEAN_TIP                  = "Wenn an, löscht \"Nehmen\" die geleerten Briefe, sobald es fertig ist (dieselbe Einstellung wie im klassischen Fenster).";
UMM_M_IN_MAILS                      = "%d Briefe";
UMM_M_IN_MAILS1                     = "%d Brief";
UMM_M_IN_UNREADN                    = "%d ungelesen";
UMM_M_IN_GOLDN                      = "%s Gold";
UMM_M_IN_GEMSN                      = "%s Diamanten";
UMM_M_IN_CODN                       = "%d Nachnahme";
UMM_M_IN_NONE                       = "Kein Brief passt.";
UMM_M_IN_SKIPCAP                    = "%d Goldbriefe bleiben im Posteingang: Dieser Charakter käme sonst über 999,999,999 Gold.";
UMM_M_IN_SKIPCAP1                   = "%d Goldbrief bleibt im Posteingang: Dieser Charakter käme sonst über 999,999,999 Gold.";
UMM_M_IN_SKIPCOD                    = "%d Nachnahme-Briefe bleiben im Posteingang: Öffne einen und bezahle, um ihn zu nehmen.";
UMM_M_IN_SKIPCOD1                   = "%d Nachnahme-Brief bleibt im Posteingang: Öffne ihn und bezahle, um ihn zu nehmen.";
UMM_M_IN_NOTHING                    = "Für diese Briefe gibt es nichts zu tun.";
UMM_M_IN_DONE                       = "Fertig.";
UMM_M_RD_FROM                       = "Von";
UMM_M_RD_PICK                       = "Klick auf einen Brief, um ihn hier zu sehen.";
UMM_M_RD_LEFT                       = "noch %s";
UMM_M_RD_READ                       = "gelesen";
UMM_M_RD_NOTREAD                    = "noch nicht gelesen";
UMM_M_RD_RETURNED                   = "an dich zurückgeschickt";
UMM_M_RD_SYSTEM                     = "vom Spiel";
UMM_M_RD_UNREADNOTE                 = "Noch nicht gelesen. Der Text erscheint, sobald du ihn liest.";
UMM_M_RD_SHOW                       = "Brief lesen";
UMM_M_RD_SHOW_TIP                   = "Zeigt den Text und jeden Gegenstand. Ein gelesener Brief bleibt nur noch 3 Tage im Posteingang (Regel des Spiels), deshalb liest die Liste Briefe nie von selbst.";
UMM_M_RD_ATTACHED                   = "Angehängt";
UMM_M_RD_ITEMS                      = "%d Gegenstände";
UMM_M_RD_ITEMS1                     = "%d Gegenstand";
UMM_M_RD_MORE                       = "+%d weitere";
UMM_M_RD_NOTHING                    = "Nichts angehängt.";
UMM_M_RD_COD                        = "Nachnahme: %s Gold dafür bezahlen";
UMM_M_RD_PAY                        = "Nachnahme zahlen";
UMM_M_RD_PAY_TIP                    = "Anhaken, um beim Nehmen dieses Briefs den Nachnahme-Preis zu zahlen.";
UMM_M_RD_TAKE                       = "Nehmen";
UMM_M_RD_TAKE_TIP                   = "Nimmt alles, was an diesem Brief hängt.";
UMM_M_RD_REPLY                      = "Antworten";
UMM_M_RD_RETURN                     = "Zurücksenden";
UMM_M_RD_DELETE                     = "Löschen";
UMM_M_RD_CAP                        = "Mit %s Gold käme dieser Charakter über 999,999,999.";
UMM_M_RD_CODGOLD                    = "Dieser Charakter hat nicht genug Gold für den Nachnahme-Preis.";
UMM_M_RD_NOARRIVE                   = "Aus diesem Brief kam nichts an (Taschen voll oder Goldgrenze).";

-- Activity (Modern/Activity.lua)
UMM_M_AC_TOTALS                     = "Diese Sitzung: %d verschickt";
UMM_M_AC_FAILED                     = "%d fehlgeschlagen";
UMM_M_AC_SKIPPED                    = "%d übersprungen";
UMM_M_AC_GOLD                       = "%s Gold verschickt";
UMM_M_AC_TAKES                      = "Gold aus %d Briefen genommen";
UMM_M_AC_TAKES1                     = "Gold aus %d Brief genommen";
UMM_M_AC_LOG                        = "Was rausging (neueste zuerst)";
UMM_M_AC_EMPTY                      = "Aus diesem Fenster wurde noch nichts verschickt.";
UMM_M_AC_CLEAR                      = "Leeren";
UMM_M_AC_CLEAR_TIP                  = "Leert diese Liste und die Summen. Deine letzten Namen bleiben.";
UMM_M_AC_NAMES                      = "Letzte Namen";
UMM_M_AC_NAMES_HELP                 = "Klick auf einen Namen, um ihm zu schreiben.";
UMM_M_AC_NAME_TIP                   = "Briefe in dieser Sitzung: %d";
UMM_M_AC_NONAMES                    = "Noch keine Post verschickt.";
UMM_M_AC_TOOK                       = "%s Gold aus dem Brief von %s entnommen";
UMM_M_AC_NOTTAKEN                   = "Gold aus dem Brief von %s ist nicht angekommen (%s)";
UMM_M_AC_SENT                       = "%s  an  %s";
UMM_M_AC_GOLDTO                     = "%s Gold";
UMM_M_AC_FAIL                       = "  fehlgeschlagen: %s";
UMM_M_AC_SKIP                       = "  übersprungen: %s";
