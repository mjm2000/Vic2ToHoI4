#ifndef HISTORY_BRANCHES_H
#define HISTORY_BRANCHES_H



#include "external/common_items/ConvenientParser.h"
#include "src/HOI4World/HoI4Focus.h"
#include <filesystem>
#include <memory>
#include <set>
#include <string>
#include <vector>



namespace HoI4
{

// A focus branch for nations that did something in the games before. EU4ToVic2 passes on what happened in EU4 as flags.
class HistoryBranch: commonItems::parser
{
  public:
	explicit HistoryBranch(std::istream& theStream);

	[[nodiscard]] bool matches(const std::string& vic2Tag,
		 const std::string& vic2Government,
		 const std::set<std::string>& vic2Flags) const;

	[[nodiscard]] const auto& getName() const { return name; }
	[[nodiscard]] int getPriority() const { return priority; }
	[[nodiscard]] const auto& getFocuses() const { return focuses; }

  private:
	std::string name;
	int priority = 0;
	int needs = 1;
	std::set<std::string> flags;
	std::set<std::string> excludedFlags;
	std::set<std::string> tags;
	std::set<std::string> governments;
	std::vector<std::shared_ptr<HoI4Focus>> focuses;
};


class HistoryBranches: commonItems::parser
{
  public:
	HistoryBranches(): HistoryBranches("Configurables/historyFocuses.txt") {}
	explicit HistoryBranches(const std::filesystem::path& file);

	// the most important branches that fit, best first
	[[nodiscard]] std::vector<HistoryBranch> getBranches(const std::string& vic2Tag,
		 const std::string& vic2Government,
		 const std::set<std::string>& vic2Flags,
		 size_t maximum) const;

  private:
	std::vector<HistoryBranch> branches;
};

} // namespace HoI4



#endif // HISTORY_BRANCHES_H
