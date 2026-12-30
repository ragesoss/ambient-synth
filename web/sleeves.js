// The same print on the shelf and the placard. The record is drawn by CSS.
export function jacket({paper, label, rings}) {
  return '<span class="record" style="--label:' + label + '" aria-hidden="true">' +
    '<svg class="cover" viewBox="0 0 100 100"><rect width="100" height="100" fill="' + paper + '"/>' +
    rings + '<rect width="100" height="100" filter="url(#grain)" opacity=".23"/></svg></span>';
}
