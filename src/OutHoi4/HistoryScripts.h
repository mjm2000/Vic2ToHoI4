#ifndef HISTORY_SCRIPTS_H
#define HISTORY_SCRIPTS_H
#include <filesystem>
#include <string>

// The Python scripts in the converter's scripts folder. They work on a finished mod, and we wait for them.
// Nothing here can fail a conversion: the mod is complete without them.
namespace helpers
{
// Runs history.py, which adds what the options in configuration.txt ask for: events, storylines, focuses and decisions.
void addHistory(const std::filesystem::path& modFolder, bool askClaude);

// Runs test_mod.py, which reports to the log and to test_report.txt in the mod.
void testMod(const std::filesystem::path& modFolder);

// People type what they like into ai_prompt, and the converter's window writes it down without escaping quotes. That derails
// our parser and that of the window, which then forgets all its settings. So quotes within the prompt become single ones.
[[nodiscard]] std::string tamePrompt(const std::string& configuration);

// The same for a file, which is only written if something changed.
void tamePromptInFile(const std::filesystem::path& configurationFile);

// A string as JSON writes it, with its quotes.
[[nodiscard]] std::string asJson(const std::string& text);
} // namespace helpers

#endif // HISTORY_SCRIPTS_H
