from typing import Callable, Dict, Any, Awaitable

import logging

from aiogram import BaseMiddleware, Bot
from aiogram.types import TelegramObject, InlineKeyboardMarkup
from aiogram.enums import ChatMemberStatus
import asyncio
import aiohttp

from config_data.config import load_config # config орнына load_config импортталады
from keyboards import inline_keyboards as ikb
from lexicon.lexicon_kz import LEXICON_KZ

logger = logging.getLogger(__name__)

class CheckSubscriptionMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any]
    ) -> Any:
        config = load_config()
        bot: Bot = data.get('bot')

        # Try to get the user object from data or event
        user = data.get('event_from_user') or getattr(event, 'from_user', None)

        # Allow /start and cases where no user is available
        if not user or (hasattr(event, 'text') and event.text == '/start'):
            return await handler(event, data)

        # If bot is missing for some reason, allow through (can't check)
        if not bot:
            return await handler(event, data)

        # Check membership in channel
        # Try a few times for transient network errors
        attempts = 3
        member = None
        for attempt in range(attempts):
            try:
                member = await bot.get_chat_member(chat_id=config.channel.chat_id, user_id=user.id)
                status = getattr(member, 'status', None)
                # Log the resolved status for debugging
                logger.debug('get_chat_member status for user %s: %s', getattr(member, 'user', None) and getattr(member.user, 'id', None), status)

                # Always log the raw status for debugging
                logger.debug('Raw membership status for user %s: %s (%s)', 
                          getattr(member.user, 'id', None), status, type(status).__name__)

                # Handle all possible ChatMemberStatus values explicitly
                if status is None:
                    is_subscribed = False
                elif isinstance(status, ChatMemberStatus):
                    # Enum comparison - handle all cases
                    is_subscribed = status in {
                        ChatMemberStatus.MEMBER,
                        ChatMemberStatus.ADMINISTRATOR,
                        ChatMemberStatus.CREATOR
                    }
                    # Log non-member cases for debugging
                    if not is_subscribed:
                        logger.info('User %s has non-member status: %s', 
                                 getattr(member.user, 'id', None), status)
                else:
                    # String comparison for older API versions
                    status_str = str(status).lower()
                    is_subscribed = status_str in {'member', 'administrator', 'creator'}
                    # Log unexpected string status
                    if not is_subscribed:
                        logger.info('User %s has string status: %s', 
                                 getattr(member.user, 'id', None), status_str)

                if is_subscribed:
                    logger.debug('User %s IS subscribed (status=%s)', 
                              getattr(member.user, 'id', None), status)
                    return await handler(event, data)

                # Not subscribed - log with more detail
                logger.info('User %s is NOT subscribed: status=%s (%s)', 
                          getattr(member.user, 'id', None), status, type(status).__name__)
                break
            except (aiohttp.ClientConnectorError, asyncio.TimeoutError) as e:
                logger.warning('Network error during get_chat_member for user %s (attempt %s/%s): %s', user.id, attempt + 1, attempts, e)
                if attempt < attempts - 1:
                    await asyncio.sleep(0.8 * (attempt + 1))
                    continue
                # After retries, give up and show friendly message instead of prompting to subscribe
                logger.warning('Persistent network error when checking channel membership: %s', e)
                try:
                    if hasattr(event, 'message') and event.message is not None:
                        await event.message.answer('Серверге қосыла алмадым — кейінірек қайта көріңіз.')
                    else:
                        await event.answer('Серверге қосыла алмадым — кейінірек қайта көріңіз.', show_alert=True)
                except Exception:
                    pass
                return
            except Exception as e:
                # Log exception — common causes: bot isn't a member/admin of the channel or invalid channel id
                logger.warning("Failed to check channel membership: %s", e)
                break

        # User is not subscribed — prompt depending on event type
        try:
            # Build keyboard and coerce to InlineKeyboardMarkup if needed
            kb = ikb.check_subscription_keyboard(config.channel.link)
            if not isinstance(kb, InlineKeyboardMarkup):
                # If builder-like object with as_markup(), call it
                if hasattr(kb, 'as_markup'):
                    try:
                        tmp = kb.as_markup()
                    except Exception:
                        tmp = None
                    # if as_markup returned a dict with inline_keyboard, convert it
                    if isinstance(tmp, dict):
                        if 'inline_keyboard' in tmp:
                            try:
                                kb = InlineKeyboardMarkup(**tmp)
                            except Exception:
                                logger.warning('Failed to convert dict to InlineKeyboardMarkup')
                                kb = None
                        else:
                            # Drop unsupported dicts (e.g., {'row_width': 1}) to avoid validation errors
                            logger.debug('Dropping unsupported keyboard dict returned by as_markup(): %s', tmp)
                            kb = None
                    else:
                        kb = tmp
                # If it's a dict with inline_keyboard field, convert
                elif isinstance(kb, dict) and 'inline_keyboard' in kb:
                    try:
                        kb = InlineKeyboardMarkup(**kb)
                    except Exception:
                        kb = None

            # Message-like events (Message)
            if hasattr(event, 'message') and event.message is not None:
                await event.message.answer(
                    LEXICON_KZ['subscribe_prompt'],
                    reply_markup=kb
                )
            else:
                # CallbackQuery or other interactive events: show alert with instructions
                await event.answer(
                    LEXICON_KZ['not_subscribed'],
                    show_alert=True
                )
        except Exception:
            # Best effort: ignore send failures and stop handler
            pass

        return