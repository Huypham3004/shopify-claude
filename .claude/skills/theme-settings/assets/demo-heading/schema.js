import { createSectionSchema } from "../../../create-schema.js";
import { sectionSchemaSettings } from "../../../snippets/_base/section/schema.js";
import { sectionHeadingSchemaSettings } from "../../../snippets/section-heading/section-heading/schema.js";

export const schema = createSectionSchema({
  name: "Demo heading",
  // Showcase pages only; the liquid hides it on page templates without a suffix.
  disabled_on: {},
  enabled_on: {
    templates: ["page"],
  },
  settings: [
    {
      type: "header",
      content: "Heading",
    },
    ...sectionHeadingSchemaSettings({
      title: "<em>Banner</em> hero",
      alignment: "center",
      title_size: "h4",
      overlineDisabled: true,
      introDisabled: true,
    }),
    {
      type: "checkbox",
      id: "divider",
      label: "Show dashed divider above",
      default: true,
    },
    {
      type: "header",
      content: "General settings",
    },
    ...sectionSchemaSettings({
      padding_top: 60,
      padding_bottom: 30,
    }),
  ],
});
