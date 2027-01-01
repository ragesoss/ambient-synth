// The same print on the shelf and the placard. The record is drawn by CSS.
export function jacket({image, paper, label, rings}) {
  const print = image ? '<img class="cover" src="' + image + '" alt="" width="256" height="256" loading="lazy">' :
    '<svg class="cover" viewBox="0 0 100 100"><rect width="100" height="100" fill="' + paper + '"/>' +
    rings + '<rect width="100" height="100" filter="url(#grain)" opacity=".23"/></svg>';
  return '<span class="record" style="--label:' + label + '" aria-hidden="true">' + print + '</span>';
}
