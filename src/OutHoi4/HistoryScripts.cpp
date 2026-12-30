#include "src/OutHoi4/HistoryScripts.h"
#include "external/common_items/Log.h"
#include <algorithm>
#include <cstdio>
#include <fstream>
#include <iterator>
#include <sstream>
#ifdef _WIN32
#include <process.h>
#else
#include <spawn.h>
#include <sys/wait.h>
extern char** environ;
#endif

namespace
{
// No shell in between: the folder is named after the save, which can contain anything.
int runScript(const std::string& script, const std::string& modFolder)
{
#ifdef _WIN32
	const auto quotedFolder = "\"" + modFolder + "\"";
	return static_cast<int>(_spawnlp(_P_WAIT, "python", "python", "-I", script.c_str(), quotedFolder.c_str(), nullptr));
#else
	std::string arguments[] = {"python3", "-I", script, modFolder};
	char* argv[] = {arguments[0].data(), arguments[1].data(), arguments[2].data(), arguments[3].data(), nullptr};
	pid_t process = 0;
	if (posix_spawnp(&process, "python3", nullptr, nullptr, argv, environ) != 0)
		return -1;
	int status = 0;
	if (waitpid(process, &status, 0) != process || !WIFEXITED(status))
		return -1;
	return WEXITSTATUS(status);
#endif
}
} // namespace

void helpers::addHistory(const std::filesystem::path& modFolder, const bool askClaude)
{
	if (askClaude)
		Log(LogLevel::Info) << "<- Asking Claude to write about your history. This takes a few minutes.";
	const auto result = runScript("scripts/history.py", modFolder.string());
	if (result == -1)
		Log(LogLevel::Warning) << "Could not run scripts/history.py, is Python 3 installed? The mod is complete, just without its history.";
	else if (result != 0)
		Log(LogLevel::Warning) << "Nothing about your history was added, see above. The mod is complete without it.";
}

void helpers::testMod(const std::filesystem::path& modFolder)
{
	Log(LogLevel::Info) << "-> Testing the mod.";
	const auto result = runScript("scripts/test_mod.py", modFolder.string());
	if (result == -1)
		Log(LogLevel::Warning) << "Could not run scripts/test_mod.py, is Python 3 installed? The mod was not tested.";
	else if (result != 0 && result != 1) // 1 is a mod with errors, which the script has reported
		Log(LogLevel::Warning) << "The test did not finish, see above.";
}

std::string helpers::tamePrompt(const std::string& configuration)
{
	auto tamed = configuration;
	for (size_t begin = 0; begin < tamed.size();)
	{
		const auto end = std::min(tamed.find('\n', begin), tamed.size());
		const auto word = tamed.find_first_not_of(" \t", begin);
		if (word < end && tamed.compare(word, 9, "ai_prompt") == 0)
		{
			const auto first = tamed.find('"', word);
			const auto last = tamed.rfind('"', end);
			if (first < end && last != std::string::npos && first < last)
				std::replace(tamed.begin() + static_cast<std::ptrdiff_t>(first) + 1, tamed.begin() + static_cast<std::ptrdiff_t>(last), '"', '\'');
		}
		begin = end + 1;
	}
	return tamed;
}

void helpers::tamePromptInFile(const std::filesystem::path& configurationFile)
{
	std::ifstream input(configurationFile, std::ios::binary);
	if (!input.is_open())
		return;
	const auto written = std::string(std::istreambuf_iterator<char>(input), {});
	input.close();
	if (const auto tamed = tamePrompt(written); tamed != written)
		std::ofstream(configurationFile, std::ios::binary) << tamed;
}

std::string helpers::asJson(const std::string& text)
{
	std::string json = "\"";
	for (const auto character: text)
	{
		if (character == '"' || character == '\\')
			json += '\\';
		if (static_cast<unsigned char>(character) < 0x20)
		{
			char escaped[8];
			std::snprintf(escaped, sizeof(escaped), "\\u%04x", static_cast<unsigned int>(character));
			json += escaped;
		}
		else
			json += character;
	}
	return json + '"';
}
