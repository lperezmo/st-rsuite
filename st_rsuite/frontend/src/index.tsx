/**
 * Single entry for every st-rsuite widget. The Python side registers ONE
 * component (st-rsuite.rsuite) and passes a `kind` discriminator in `data`;
 * this module routes it to the matching React component. One shared bundle
 * means one network fetch and one cached copy of React/RSuite per page,
 * instead of one per widget type.
 */
import "rsuite/dist/rsuite-no-reset.min.css";
import { FC } from "react";
import { createRsuiteRenderer, RendererProps } from "./shared/renderer";
import CarouselComponent from "./carousel/Carousel";
import CascaderComponent from "./cascader/Cascader";
import CheckPickerComponent from "./check_picker/CheckPicker";
import CheckTreeComponent from "./check_tree/CheckTree";
import CheckTreePickerComponent from "./check_tree_picker/CheckTreePicker";
import DateInputComponent from "./date_input/DateInput";
import DatePickerComponent from "./date_picker/DatePicker";
import DateRangeInputComponent from "./date_range_input/DateRangeInput";
import DateRangePickerComponent from "./date_range_picker/DateRangePicker";
import MultiCascadeTreeComponent from "./multi_cascade_tree/MultiCascadeTree";
import PinInputComponent from "./pin_input/PinInput";
import RadioTileComponent from "./radio_tile/RadioTile";
import SelectPickerComponent from "./select_picker/SelectPicker";
import TagPickerComponent from "./tag_picker/TagPicker";
import TimePickerComponent from "./time_picker/TimePicker";
import TimeRangePickerComponent from "./time_range_picker/TimeRangePicker";
import TimelineComponent from "./timeline/Timeline";
import TreePickerComponent from "./tree_picker/TreePicker";

// Keys match the widget module names under st_rsuite/ (the Python side sends
// data.kind = its module name). Each widget keeps its own precise State/Data
// types internally; the registry erases them because the discriminated union
// is only resolvable at runtime.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const registry: Record<string, FC<any>> = {
  carousel: CarouselComponent,
  cascader: CascaderComponent,
  check_picker: CheckPickerComponent,
  check_tree: CheckTreeComponent,
  check_tree_picker: CheckTreePickerComponent,
  date_input: DateInputComponent,
  date_picker: DatePickerComponent,
  date_range_input: DateRangeInputComponent,
  date_range_picker: DateRangePickerComponent,
  multi_cascade_tree: MultiCascadeTreeComponent,
  pin_input: PinInputComponent,
  radio_tile: RadioTileComponent,
  select_picker: SelectPickerComponent,
  tag_picker: TagPickerComponent,
  time_picker: TimePickerComponent,
  time_range_picker: TimeRangePickerComponent,
  timeline: TimelineComponent,
  tree_picker: TreePickerComponent,
};

const Dispatcher: FC<RendererProps> = ({ data, setStateValue }) => {
  const kind = typeof data.kind === "string" ? data.kind : "";
  // Own keys only, so a kind such as "constructor" cannot resolve to an
  // Object.prototype member and be rendered as a component.
  const Widget = Object.hasOwn(registry, kind) ? registry[kind] : undefined;
  if (!Widget) {
    return (
      <div>Unknown st-rsuite widget kind: {kind || String(data.kind)}</div>
    );
  }
  return <Widget data={data} setStateValue={setStateValue} />;
};

export default createRsuiteRenderer<
  Record<string, unknown>,
  Record<string, unknown>
>(Dispatcher);
