#include "src/HOI4World/FocusTrees/HistoryBranches.h"
#include "external/common_items/CommonRegexes.h"
#include "external/common_items/ParserHelpers.h"
#include <algorithm>
#include <sstream>



HoI4::HistoryBranch::HistoryBranch(std::istream& theStream)
{
	registerKeyword("name", [this](std::istream& theStream) {
		name = commonItems::getString(theStream);
	});
	registerKeyword("priority", [this](std::istream& theStream) {
		priority = commonItems::getInt(theStream);
	});
	registerKeyword("needs", [this](std::istream& theStream) {
		needs = commonItems::getInt(theStream);
	});
	registerKeyword("flag", [this](std::istream& theStream) {
		flags.insert(commonItems::getString(theStream));
	});
	registerKeyword("not", [this](std::istream& theStream) {
		excludedFlags.insert(commonItems::getString(theStream));
	});
	registerKeyword("tag", [this](std::istream& theStream) {
		tags.insert(commonItems::getString(theStream));
	});
	registerKeyword("government", [this](std::istream& theStream) {
		governments.insert(commonItems::getString(theStream));
	});
	registerKeyword("focus", [this](std::istream& theStream) {
		focuses.push_back(std::make_shared<HoI4Focus>(theStream));
	});
	registerRegex(commonItems::catchallRegex, commonItems::ignoreItem);
	parseStream(theStream);
	clearRegisteredKeywords();
}


bool HoI4::HistoryBranch::matches(const std::string& vic2Tag,
	 const std::string& vic2Government,
	 const std::set<std::string>& vic2Flags) const
{
	if (std::ranges::any_of(excludedFlags, [&vic2Flags](const std::string& flag) {
			 return vic2Flags.contains(flag);
		 }))
	{
		return false;
	}

	// "a+b" asks for both flags
	const auto isSet = [&vic2Flags](const std::string& rule) {
		std::stringstream parts(rule);
		std::string flag;
		while (std::getline(parts, flag, '+'))
		{
			if (!vic2Flags.contains(flag))
			{
				return false;
			}
		}
		return true;
	};
	const auto matched = std::ranges::count_if(flags, isSet) + (tags.contains(vic2Tag) ? 1 : 0) +
								(governments.contains(vic2Government) ? 1 : 0);
	return matched >= needs;
}


HoI4::HistoryBranches::HistoryBranches(const std::filesystem::path& file)
{
	registerKeyword("history_branch", [this](std::istream& theStream) {
		HistoryBranch branch(theStream);
		if (!branch.getFocuses().empty())
		{
			branches.push_back(std::move(branch));
		}
	});
	registerRegex(commonItems::catchallRegex, commonItems::ignoreItem);
	parseFile(file);
	clearRegisteredKeywords();

	std::ranges::stable_sort(branches, [](const HistoryBranch& a, const HistoryBranch& b) {
		return a.getPriority() > b.getPriority();
	});
}


std::vector<HoI4::HistoryBranch> HoI4::HistoryBranches::getBranches(const std::string& vic2Tag,
	 const std::string& vic2Government,
	 const std::set<std::string>& vic2Flags,
	 size_t maximum) const
{
	std::vector<HistoryBranch> fitting;
	for (const auto& branch: branches)
	{
		if (fitting.size() < maximum && branch.matches(vic2Tag, vic2Government, vic2Flags))
		{
			fitting.push_back(branch);
		}
	}
	return fitting;
}
