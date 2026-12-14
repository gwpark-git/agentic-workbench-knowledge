import {button, element, source} from './view';
import {rows} from './rules';

// The review is ephemeral. Only the trusted receiver retains the association.
export function linkedWork(panel, api, epoch) {
  const box = element('section'), detail = element('div'), status = element('p');
  status.setAttribute('role', 'status');
  let path, busy = false, change = 0;
  const review = button('Review linked request', async () => {
    if (busy) return;
    busy = review.disabled = true;
    const generation = change;
    detail.replaceChildren();
    status.textContent = '';
    try {
      const current = () => {
        if (panel.context.path !== path || rows(panel).length || panel.context.model.dirty)
          throw Error('Use the saved linked notebook without Rule Cells. Review after saving.');
        const model = panel.content.activeCell?.model;
        if (!model || !['code', 'markdown'].includes(model.type)) throw Error('Select a Code or Markdown cell.');
        return {epoch:epoch(), path, cell:model.id, source:model.sharedModel.getSource(), kind:model.type};
      };
      const body = current();
      const plan = await api('linked-preview', body);
      if (generation !== change) return;
      const send = button('Send linked request', async () => {
        if (busy) return;
        busy = review.disabled = send.disabled = true;
        try {
          if (generation !== change || JSON.stringify(current()) !== JSON.stringify(body))
            throw Error('Selection changed. Review again.');
          detail.replaceChildren();
          status.textContent = 'Sending…';
          try {
            await api('linked-send', {...body, action:plan.action, review:plan.review});
            if (generation === change) status.textContent = 'Acknowledged. Open Linked work in Studio and select ' + plan.action.slice(0,8) + '.';
          } catch (error) {
            if (generation === change) status.textContent = error.message +
              ' No confirmed reply here. Check ' + plan.action.slice(0,8) + ' in Studio under Linked work before sending again.';
          }
        } catch (error) { status.textContent = error.message; }
        finally { busy = review.disabled = false; }
      });
      detail.append(element('p', plan.action.slice(0,8) + ' · ' + plan.target + ' · ' + plan.profile + ' · ' + plan.document + ' · ' + plan.anchor),
        element('p', 'Only this saved cell and passage will be sent as text. The destination may use an external provider. Studio retains both for review. Each new send creates a separate request.'),
        source(plan.source), source(plan.excerpt), element('small', plan.edition), send);
    } catch (error) { if (generation === change) status.textContent = error.message; }
    finally { busy = review.disabled = false; }
  });
  box.hidden = true;
  box.append(review, detail, status);
  return {box, configure(value) {
    change++;
    detail.replaceChildren();
    status.textContent = '';
    path = value;
    box.hidden = !path || path !== panel.context.path;
  }};
}
