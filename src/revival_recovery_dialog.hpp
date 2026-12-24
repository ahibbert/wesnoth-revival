// SPDX-License-Identifier: GPL-2.0-or-later
// Included only by the iOS launcher. The package transform supplies the matching layout.
#pragma once

#ifdef __IPHONEOS__

#include "gui/auxiliary/find_widget.hpp"
#include "gui/dialogs/modal_dialog.hpp"
#include "gui/widgets/retval.hpp"
#include "gui/widgets/styled_widget.hpp"
#include "gui/widgets/window.hpp"

namespace gui2::dialogs
{

class revival_recovery final : public modal_dialog
{
public:
    revival_recovery()
        : modal_dialog(window_id())
    {
        // A headless plugin must not turn this confirmation into implicit consent.
        set_allow_plugin_skip(false);
    }

private:
    const std::string& window_id() const override;

    void pre_show(window& current) override
    {
        current.set_click_dismiss(false);
        // Preserve scrolling/keyboard access to long translated warning text.
        auto& body = find_widget<styled_widget>(&current, "label", false);
        current.keyboard_capture(&body);
    }
};

REGISTER_DIALOG(revival_recovery)

inline bool confirm_older_save()
{
    revival_recovery dialog;
    const bool accepted = dialog.show();
    return accepted && dialog.get_retval() == retval::OK;
}

} // namespace gui2::dialogs

#endif // __IPHONEOS__
