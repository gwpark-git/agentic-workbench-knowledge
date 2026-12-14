"""One explicitly commissioned saved-cell request, separate from managed studies."""
import asyncio

from jupyter_core.utils import ensure_async

from .editing import InterfaceError, fields


async def linked_request(handler, workbench, operation, body):
    actor = handler.current_user.username
    link = workbench.application_link
    send = operation == 'linked-send'
    fields(body, ['epoch', 'path', 'cell', 'source', 'kind'] + (['action', 'review'] if send else []))
    if (link is None or workbench.studies is not None or actor != link.principal
            or body['epoch'] != workbench.epoch or body['path'] != link.notebook):
        raise InterfaceError('Check the original linked notebook and account.')
    from wb_python.notebook_rules import rule_rows
    from wb_python.errors import WorkbenchError
    if not await ensure_async(handler.authorizer.is_authorized(handler, handler.current_user, 'read', 'contents')):
        raise InterfaceError('This account cannot read the notebook.')
    saved = await ensure_async(handler.contents_manager.get(link.notebook, content=True, type='notebook'))
    cells = saved['content']['cells']
    if rule_rows(cells):
        raise InterfaceError('Use the managed connection for a notebook with Rule Cells.')
    found = [c for c in cells if c.get('id') == body['cell']]
    if (len(found) != 1 or found[0].get('cell_type') != body['kind']
            or found[0].get('source') != body['source']):
        raise InterfaceError('Save and review the exact selected cell before sending.')
    args = [actor, body['cell'], body['kind'], body['source']]
    try:
        if send:
            return await asyncio.to_thread(link.send, *args, body['action'], body['review'])
        return await asyncio.to_thread(link.preview, *args)
    except WorkbenchError as error:
        raise InterfaceError(f'Linked request unavailable ({error.code}). Check original work in Studio.') from None
