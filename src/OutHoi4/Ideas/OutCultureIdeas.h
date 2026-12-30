#ifndef OUT_CULTURE_IDEAS_H
#define OUT_CULTURE_IDEAS_H



#include "src/V2World/Culture/CultureGroups.h"
#include "src/V2World/Localisations/Vic2Localisations.h"
#include <filesystem>
#include <set>
#include <string>



namespace HoI4
{

// Every country gets the idea culture_<its primary culture>. The blank mod has these for the cultures known when it was
// made; this adds the idea, name and picture for the ones it lacks. A missing picture is that of a culture of the same
// group.
void OutputMissingCultureIdeas(const std::filesystem::path& output_folder,
	 const std::set<std::string>& used_cultures,
	 const Vic2::CultureGroups& culture_groups,
	 const Vic2::Localisations& vic2_localisations);

} // namespace HoI4



#endif // OUT_CULTURE_IDEAS_H
